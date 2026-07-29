import uuid

import pytest

from app.security import create_access_token, decode_access_token, hash_password, verify_password


def test_password_hash_round_trip() -> None:
    password_hash = hash_password("a-long-and-safe-password")
    assert verify_password("a-long-and-safe-password", password_hash)
    assert not verify_password("incorrect-password", password_hash)


def test_access_token_round_trip() -> None:
    user_id = uuid.uuid4()
    assert decode_access_token(create_access_token(user_id)) == user_id


def test_invalid_access_token_is_rejected() -> None:
    with pytest.raises(ValueError):
        decode_access_token("not-a-token")
