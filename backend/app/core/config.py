from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SI Overseas CGM AI Servdesk API"
    api_prefix: str = "/api/v1"
    database_url: str = "postgresql+pg8000://postgres:postgres@localhost:5432/si_overseas"
    jwt_secret_key: str = "dev-secret-change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 720
    vision_model_name: str = "mock-vision-model"
    prompt_version: str = "af-v1"
    case_version: str = "case-v1"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
