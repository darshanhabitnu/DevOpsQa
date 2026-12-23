from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DATABASE_URL: str = "postgresql+psycopg://devqa:devqa@localhost:5432/devqa"
    REDIS_URL: str = "redis://localhost:6379/0"
    JWT_SECRET: str = "dev-jwt-secret-change-me"
    SECRET_KEY_FERNET: str = "ZmDfcTF7_60GrrY167zsiPd67pEvs0aGOv2oasOM1Pg="  # dev only
    WEBHOOK_SECRET: str = "dev-webhook-secret"
    PUBLIC_URL: str = "http://localhost:8000"
    ALLOW_INSECURE_DEFAULTS: bool = False
    BUILD_WORKDIR: str = "/tmp/devqa-builds"
    BUILD_TIMEOUT: int = 900
    TEST_TIMEOUT: int = 600


settings = Settings()


_DEFAULTS = Settings.model_fields


def insecure_defaults(s: Settings) -> list[str]:
    """Names of secrets that are still defaults/placeholders or too weak."""
    bad = []
    for name in ("JWT_SECRET", "WEBHOOK_SECRET"):
        v = getattr(s, name)
        if v == _DEFAULTS[name].default or len(v) < 32:
            bad.append(name)
    from cryptography.fernet import Fernet
    try:
        Fernet(s.SECRET_KEY_FERNET.encode())
        if s.SECRET_KEY_FERNET == _DEFAULTS["SECRET_KEY_FERNET"].default:
            bad.append("SECRET_KEY_FERNET")
    except Exception:
        bad.append("SECRET_KEY_FERNET")
    return bad


def enforce_secure_settings() -> None:
    bad = insecure_defaults(settings)
    if bad and not settings.ALLOW_INSECURE_DEFAULTS:
        raise RuntimeError(f"Refusing to start with default/weak secrets: {', '.join(bad)}. "
                           "Set real values in .env (see docs/INSTALL.md).")
