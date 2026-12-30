from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-only-secret-change-me-0123456789abcdef"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="FINEDGE_", extra="ignore")

    env: str = "development"
    database_url: str = "sqlite:///./finedge.db"
    jwt_secret: str = DEV_SECRET
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    mail_from: str = ""
    test_mail_dir: str = ""
    access_token_minutes: int = 30
    cors_origins: list[str] = []

    @property
    def is_dev(self) -> bool:
        return self.env in {"development", "test"}

    @model_validator(mode="after")
    def require_real_secret(self) -> "Settings":
        if not self.is_dev and (self.jwt_secret == DEV_SECRET or len(self.jwt_secret) < 32):
            raise ValueError("FINEDGE_JWT_SECRET must be a unique value of 32+ characters outside development")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
