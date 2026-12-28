from app.security.passwords import hash_password, verify_password


def test_password_hash_roundtrip() -> None:
    password = "fictional-test-credential-123"
    first = hash_password(password)
    second = hash_password(password)

    assert first.startswith("$argon2")
    assert password not in first
    assert first != second
    assert verify_password(password, first)
    assert not verify_password("not-the-right-password", first)
