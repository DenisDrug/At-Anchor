from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = (
        "postgresql+psycopg://at_anchor:at_anchor@localhost:5432/at_anchor"
    )
    # Если пусто, API доступен без авторизации (только для локальной сети).
    api_token: str = ""
    # Ключ OpenWeatherMap хранится только на сервере и не попадает в APK.
    owm_api_key: str = ""


settings = Settings()
