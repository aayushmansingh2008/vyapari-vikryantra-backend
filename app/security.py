
import hashlib
import secrets

from pwdlib import PasswordHash


SESSION_EXPIRE_HOURS = 24

password_hash = PasswordHash.recommended()


# Used for timing protection when a username does not exist.
DUMMY_PASSWORD_HASH = password_hash.hash(
    "dummy_password_for_timing_protection"
)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:
    return password_hash.verify(
        plain_password,
        hashed_password
    )


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()
