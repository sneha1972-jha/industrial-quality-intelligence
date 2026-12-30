"""Password hashing and rules."""

import secrets
import threading
import unicodedata

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 128
MIN_DIFFERENT_CHARACTERS = 5

# Argon2id with the settings that OWASP recommends. Each calculation needs 19 MiB of memory.
_hasher = PasswordHasher(time_cost=2, memory_cost=19_456, parallelism=1)

# Many simultaneous logins must not use up the memory of the server.
_slots = threading.BoundedSemaphore(4)

# Checked when an account does not exist, so that the answer takes the same time.
_UNKNOWN_ACCOUNT_HASH = _hasher.hash(secrets.token_urlsafe(32))


def _normalize(password: str) -> str:
    """The same characters can be encoded differently on different keyboards."""
    return unicodedata.normalize("NFKC", password)


def hash_password(password: str) -> str:
    with _slots:
        return _hasher.hash(_normalize(password))


def verify_password(password_hash: str | None, password: str) -> bool:
    """Without a hash, do the same work and return False."""
    with _slots:
        try:
            _hasher.verify(password_hash or _UNKNOWN_ACCOUNT_HASH, _normalize(password))
        except (VerificationError, InvalidHashError):
            return False
    return password_hash is not None


def needs_new_hash(password_hash: str) -> bool:
    """Whether the hash was made with other settings than today's."""
    return _hasher.check_needs_rehash(password_hash)


def find_password_problem(password: str, username: str) -> str | None:
    """Return why a password is not acceptable, or None."""
    normalized = _normalize(password)
    if len(normalized) < MIN_PASSWORD_LENGTH:
        return f"The password needs at least {MIN_PASSWORD_LENGTH} characters"
    if len(password) > MAX_PASSWORD_LENGTH:
        return f"The password can have at most {MAX_PASSWORD_LENGTH} characters"
    if len(set(normalized)) < MIN_DIFFERENT_CHARACTERS:
        return "The password repeats too few different characters"
    if username.lower() in normalized.lower():
        return "The password must not contain the user name"
    return None


def generate_temporary_password() -> str:
    return secrets.token_urlsafe(15)
