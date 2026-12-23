from app.security.crypto import decrypt, encrypt, redact


def test_roundtrip_and_not_plaintext():
    c = encrypt("ghp_secret")
    assert c != "ghp_secret"
    assert decrypt(c) == "ghp_secret"


def test_redact():
    assert redact("tok abc123", ["abc123"]) == "tok ***"
    assert redact("x", ["", None]) == "x"
