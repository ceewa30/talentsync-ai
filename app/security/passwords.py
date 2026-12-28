from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()
# Perform comparable work when an account does not exist.
DUMMY_PASSWORD_HASH = password_hash.hash("not-a-real-user-password")


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, encoded: str) -> bool:
    return password_hash.verify(password, encoded)
