from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Automated Failure Intelligence Platform"
    database_url: str = "postgresql+asyncpg://failure_user:failure_password@localhost:5432/failure_intelligence"
    cors_origins: str = "http://localhost:5173"
    correlation_threshold: float = 0.60
    history_limit: int = 250

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
