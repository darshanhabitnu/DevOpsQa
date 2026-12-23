from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://devqa:devqa@localhost:5432/devqa"
    REDIS_URL: str = "redis://localhost:6379/0"
    JWT_SECRET: str = "dev-jwt-secret-change-me"
    SECRET_KEY_FERNET: str = "ZmDfcTF7_60GrrY167zsiPd67pEvs0aGOv2oasOM1Pg="  # dev only
    WEBHOOK_SECRET: str = "dev-webhook-secret"
    PUBLIC_URL: str = "http://localhost:8000"
    BUILD_WORKDIR: str = "/tmp/devqa-builds"
    BUILD_TIMEOUT: int = 900
    TEST_TIMEOUT: int = 600


settings = Settings()
