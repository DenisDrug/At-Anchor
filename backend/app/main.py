import hashlib
import hmac
import re
from datetime import UTC, datetime, timedelta
from secrets import compare_digest, token_urlsafe
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import Note, User, UserSession
from app.schemas import (
    AuthOut,
    LoginIn,
    NoteIn,
    NoteOut,
    RegisterIn,
    SyncRequest,
    SyncResponse,
    UserOut,
)

app = FastAPI(title="At Anchor API", version="0.1.0")

OWM_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
OWM_FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"
OWM_GEO_URL = "https://api.openweathermap.org/geo/1.0/direct"
SESSION_LIFETIME = timedelta(days=30)


def _session_is_active(user_session: UserSession | None) -> bool:
    if user_session is None:
        return False
    expires_at = user_session.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return expires_at > datetime.now(UTC)


def verify_token(
    authorization: Annotated[str | None, Header()] = None,
    session: Session = Depends(get_session),
) -> None:
    """Проверяет Bearer-токен, если он задан в настройках."""
    expected = settings.api_token
    if not expected:
        return
    if authorization is None or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API token"
        )
    supplied = authorization[7:].strip()
    is_api_token = compare_digest(supplied, expected)
    user_session = session.scalar(
        select(UserSession).where(UserSession.token_hash == _token_hash(supplied))
    )
    is_session = _session_is_active(user_session)
    if not is_api_token and not is_session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API token",
        )


SessionDep = Annotated[Session, Depends(get_session)]
router = APIRouter(prefix="/api/v1")
auth_router = APIRouter(prefix="/api/v1/auth")


def _password_hash(password: str) -> str:
    salt = __import__("secrets").token_hex(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 310_000)
    return f"pbkdf2_sha256${salt}${derived.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, salt, digest = stored.split("$", 2)
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 310_000
        ).hex()
        return algorithm == "pbkdf2_sha256" and hmac.compare_digest(actual, digest)
    except (ValueError, TypeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def current_user(
    authorization: Annotated[str | None, Header()] = None, session: Session = Depends(get_session)
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid or missing session token")
    digest = _token_hash(authorization[7:].strip())
    user_session = session.scalar(select(UserSession).where(UserSession.token_hash == digest))
    user = session.get(User, user_session.user_id) if _session_is_active(user_session) else None
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return user


def _new_session(session: Session, user: User) -> AuthOut:
    token = token_urlsafe(32)
    session.add(
        UserSession(
            user_id=user.id,
            token_hash=_token_hash(token),
            expires_at=datetime.now(UTC) + SESSION_LIFETIME,
        )
    )
    session.commit()
    return AuthOut(token=token, name=user.name, email=user.email)


@auth_router.post("/register", response_model=AuthOut, status_code=201)
def register(payload: RegisterIn, session: SessionDep) -> AuthOut:
    email = payload.email.strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise HTTPException(status_code=422, detail="Invalid email")
    if session.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Account already exists")
    user = User(
        name=payload.name.strip(), email=email, password_hash=_password_hash(payload.password)
    )
    session.add(user)
    session.flush()
    return _new_session(session, user)


@auth_router.post("/login", response_model=AuthOut)
def login(payload: LoginIn, session: SessionDep) -> AuthOut:
    email = payload.email.strip().lower()
    user = session.scalar(select(User).where(User.email == email))
    if user is None or not _verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return _new_session(session, user)


@auth_router.post("/logout", status_code=204)
def logout(
    authorization: Annotated[str | None, Header()] = None, session: Session = Depends(get_session)
) -> None:
    if authorization and authorization.startswith("Bearer "):
        session.query(UserSession).filter(
            UserSession.token_hash == _token_hash(authorization[7:].strip())
        ).delete()
        session.commit()


@auth_router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(current_user)]) -> UserOut:
    return UserOut(name=user.name, email=user.email)


@app.get("/health")
def health(session: SessionDep) -> dict[str, str]:
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


def _owm_json(url: str, params: dict[str, Any]) -> Any:
    """Запрос к OpenWeatherMap; ключ добавляется только на сервере."""
    key = settings.owm_api_key.strip()
    if not key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Weather service is not configured",
        )

    try:
        response = httpx.get(
            url,
            params={**params, "appid": key},
            timeout=10.0,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather service is unavailable",
        ) from exc

    try:
        data = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather service returned invalid JSON",
        ) from exc
    if not isinstance(data, dict | list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather service returned invalid data",
        )
    return data


@router.get("/geocode")
def geocode(
    q: Annotated[str, Query(min_length=2, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=10)] = 5,
) -> Any:
    """Поиск населённых пунктов для выбора места погоды; ключ остаётся на сервере."""
    return _owm_json(OWM_GEO_URL, {"q": q.strip(), "limit": limit})


@router.get("/weather")
def weather(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    lang: Annotated[str, Query(min_length=2, max_length=8)] = "ru",
    units: Annotated[str, Query(pattern="^(metric|imperial|standard)$")] = "metric",
) -> dict[str, Any]:
    """Публичная погода для гостевого режима; ключ остаётся на сервере."""
    return _owm_json(
        OWM_WEATHER_URL,
        {"lat": lat, "lon": lon, "units": units, "lang": lang},
    )


@router.get("/forecast")
def forecast(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    lang: Annotated[str, Query(min_length=2, max_length=8)] = "ru",
    units: Annotated[str, Query(pattern="^(metric|imperial|standard)$")] = "metric",
    cnt: Annotated[int, Query(ge=1, le=40)] = 40,
) -> dict[str, Any]:
    """Публичный почасовой прогноз для гостевого режима."""
    return _owm_json(
        OWM_FORECAST_URL,
        {
            "lat": lat,
            "lon": lon,
            "units": units,
            "lang": lang,
            "cnt": cnt,
        },
    )


def _upsert(session: Session, payload: NoteIn, user_id: int) -> Note:
    note = session.scalar(
        select(Note).where(Note.user_id == user_id, Note.client_id == payload.client_id)
    )
    if note is None:
        note = Note(**payload.model_dump(), user_id=user_id)
        session.add(note)
    else:
        for field, value in payload.model_dump().items():
            setattr(note, field, value)
    return note


def _serialize(note: Note) -> NoteOut:
    return NoteOut.model_validate(note)


@router.post("/notes/sync", response_model=SyncResponse)
def sync_notes(
    payload: SyncRequest, session: SessionDep, user: Annotated[User, Depends(current_user)]
) -> SyncResponse:
    """Идемпотентно принимает заметки клиента и возвращает все заметки сервера."""
    accepted: list[str] = []
    seen: set[str] = set()
    for incoming in payload.notes:
        _upsert(session, incoming, user.id)
        if incoming.client_id not in seen:
            seen.add(incoming.client_id)
            accepted.append(incoming.client_id)
    session.commit()

    notes = session.scalars(
        select(Note).where(Note.user_id == user.id).order_by(Note.date, Note.time, Note.id)
    ).all()
    return SyncResponse(accepted=accepted, notes=[_serialize(note) for note in notes])


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(
    payload: NoteIn, session: SessionDep, user: Annotated[User, Depends(current_user)]
) -> NoteOut:
    note = _upsert(session, payload, user.id)
    session.commit()
    session.refresh(note)
    return _serialize(note)


@router.get("/notes", response_model=list[NoteOut])
def list_notes(
    session: SessionDep,
    user: Annotated[User, Depends(current_user)],
    date: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
) -> list[NoteOut]:
    query = (
        select(Note)
        .where(Note.user_id == user.id, Note.deleted.is_(False))
        .order_by(Note.date, Note.time, Note.id)
    )
    if date is not None:
        query = query.where(Note.date == date)
    return [_serialize(note) for note in session.scalars(query).all()]


@router.get("/notes/{client_id}", response_model=NoteOut)
def get_note(
    client_id: str, session: SessionDep, user: Annotated[User, Depends(current_user)]
) -> NoteOut:
    note = session.scalar(
        select(Note).where(
            Note.client_id == client_id, Note.user_id == user.id, Note.deleted.is_(False)
        )
    )
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return _serialize(note)


app.include_router(router)
app.include_router(auth_router)
