from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Automated Failure Intelligence Platform"
    database_url: str = "postgresql+asyncpg://failure_user:failure_password@localhost:5432/failure_intelligence"
    cors_origins: str = "http://localhost:5173"
    correlation_threshold: float = 0.60
    history_limit: int = 250
    demo_seed: bool = True
    auth_required: bool = False
    admin_api_key: str = ""
    analyst_api_key: str = ""
    ingest_api_key: str = ""
    viewer_api_key: str = ""
    ai_base_url: str = "https://api.openai.com/v1"
    ai_api_key: str = ""
    embedding_model: str = ""
    rca_model: str = ""
    ai_timeout_seconds: float = 30
    slack_webhook_url: str = ""
    jira_base_url: str = ""
    jira_email: str = ""
    jira_api_token: str = ""
    jira_project_key: str = ""
    github_token: str = ""
    github_issue_repo: str = ""
    otel_enabled: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
