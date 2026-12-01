"""Password hashing and opaque session tokens.

* Passwords: bcrypt (cost from settings, 12 by default). bcrypt only reads 72 bytes, so longer passwords are
  rejected at the schema level instead of being silently truncated.
* Session and CSRF tokens: 256-bit random values. Only their SHA-256 hashes are stored, so a database leak
  does not reveal usable session cookies.
"""

import hashlib
import hmac
import secrets

import bcrypt

BCRYPT_MAX_BYTES = 72

# Verifying against this when the account doesn't exist keeps login timing the same for known and unknown emails.
_DUMMY_HASH = bcrypt.hashpw(b"stacknova-timing-guard", bcrypt.gensalt(rounds=4)).decode()


def hash_password(password: str, *, rounds: int = 12) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=rounds)).decode("utf-8")


def verify_password(password: str, password_hash: str | None) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), (password_hash or _DUMMY_HASH).encode("utf-8"))
    except ValueError:  # malformed hash or over-long input
        return False


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(token: str, expected_hash: str) -> bool:
    return hmac.compare_digest(token_hash(token), expected_hash)
