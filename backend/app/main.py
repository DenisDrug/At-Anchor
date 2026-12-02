from secrets import compare_digest
from typing import Annotated, Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, status
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_session
from app.models import Note
from app.schemas import NoteIn, NoteOut, SyncRequest, SyncResponse

app = FastAPI(title="At Anchor API", version="0.1.0")

OWM_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
OWM_FORECAST_URL = "https://api.openweathermap.org/data/2.5/forecast"


def verify_token(
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    """Проверяет Bearer-токен, если он задан в настройках."""
    expected = settings.api_token
    if not expected:
        return
    if authorization is None or not compare_digest(
        authorization, f"Bearer {expected}"
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API token",
        )


SessionDep = Annotated[Session, Depends(get_session)]
router = APIRouter(prefix="/api/v1", dependencies=[Depends(verify_token)])


@app.get("/health")
def health(session: SessionDep) -> dict[str, str]:
    session.execute(text("SELECT 1"))
    return {"status": "ok"}


def _owm_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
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
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather service returned invalid data",
        )
    return data


@router.get("/weather")
def weather(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    lang: Annotated[str, Query(min_length=2, max_length=8)] = "ru",
    units: Annotated[str, Query(pattern="^(metric|imperial|standard)$")] = "metric",
) -> dict[str, Any]:
    """Прокси OpenWeatherMap: ключ остаётся на сервере, не в APK."""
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
    """Почасовой прогноз на 5 дней через серверный прокси."""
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


def _upsert(session: Session, payload: NoteIn) -> Note:
    note = session.scalar(select(Note).where(Note.client_id == payload.client_id))
    if note is None:
        note = Note(**payload.model_dump())
        session.add(note)
    else:
        for field, value in payload.model_dump().items():
            setattr(note, field, value)
    return note


def _serialize(note: Note) -> NoteOut:
    return NoteOut.model_validate(note)


@router.post("/notes/sync", response_model=SyncResponse)
def sync_notes(payload: SyncRequest, session: SessionDep) -> SyncResponse:
    """Идемпотентно принимает заметки клиента и возвращает все заметки сервера."""
    accepted: list[str] = []
    seen: set[str] = set()
    for incoming in payload.notes:
        _upsert(session, incoming)
        if incoming.client_id not in seen:
            seen.add(incoming.client_id)
            accepted.append(incoming.client_id)
    session.commit()

    notes = session.scalars(
        select(Note).order_by(Note.date, Note.time, Note.id)
    ).all()
    return SyncResponse(accepted=accepted, notes=[_serialize(note) for note in notes])


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteIn, session: SessionDep) -> NoteOut:
    note = _upsert(session, payload)
    session.commit()
    session.refresh(note)
    return _serialize(note)


@router.get("/notes", response_model=list[NoteOut])
def list_notes(
    session: SessionDep,
    date: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}-\d{2}$")] = None,
) -> list[NoteOut]:
    query = select(Note).order_by(Note.date, Note.time, Note.id)
    if date is not None:
        query = query.where(Note.date == date)
    return [_serialize(note) for note in session.scalars(query).all()]


@router.get("/notes/{client_id}", response_model=NoteOut)
def get_note(client_id: str, session: SessionDep) -> NoteOut:
    note = session.scalar(select(Note).where(Note.client_id == client_id))
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return _serialize(note)


app.include_router(router)
