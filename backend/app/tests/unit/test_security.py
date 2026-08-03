import pytest

from app.core.security import (
    TokenPayloadError,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)


def test_password_hash_roundtrip():
    hashed = hash_password("correct-horse-battery")
    assert verify_password("correct-horse-battery", hashed)
    assert not verify_password("wrong-password", hashed)


def test_password_hash_is_salted_differently_each_time():
    h1 = hash_password("same-password")
    h2 = hash_password("same-password")
    assert h1 != h2


def test_access_token_roundtrip():
    token = create_token("user-123", "access")
    payload = decode_token(token, expected_type="access")
    assert payload["sub"] == "user-123"
    assert payload["type"] == "access"


def test_refresh_token_rejected_as_access_token():
    token = create_token("user-123", "refresh")
    with pytest.raises(TokenPayloadError):
        decode_token(token, expected_type="access")


def test_tampered_token_rejected():
    token = create_token("user-123", "access")
    tampered = token[:-1] + ("A" if token[-1] != "A" else "B")
    with pytest.raises(TokenPayloadError):
        decode_token(tampered, expected_type="access")
