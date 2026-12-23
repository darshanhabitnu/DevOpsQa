from cryptography.fernet import Fernet

from app.config import settings


def _f() -> Fernet:
    return Fernet(settings.SECRET_KEY_FERNET.encode())


def encrypt(plaintext: str) -> str:
    return _f().encrypt(plaintext.encode()).decode()


def decrypt(ciphertext: str) -> str:
    return _f().decrypt(ciphertext.encode()).decode()


def redact(text: str, secrets: list) -> str:
    for s in secrets:
        if s:
            text = text.replace(s, "***")
    return text
