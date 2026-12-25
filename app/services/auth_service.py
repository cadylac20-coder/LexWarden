"""Password hashing, login rules and session tokens (standard library only)."""
import base64
import hashlib
import hmac
import os
import re
import secrets
import unicodedata

USER_ID_RE = re.compile(r"^[A-Za-z0-9._-]{3,32}$")
MIN_PASSWORD = 8
MAX_PASSWORD = 128
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 10

_N, _R, _P = 2 ** 14, 8, 1   # scrypt cost settings (about 16 MB of memory per check)


def normalise_user_id(user_id: str) -> str:
    """User ids are not case sensitive: 'Alice' and 'alice' are the same account."""
    return (user_id or "").strip().lower()


def validate_credentials(user_id: str, password: str) -> str | None:
    """Returns a message for the person if something is wrong, otherwise None."""
    if not USER_ID_RE.match((user_id or "").strip()):
        return "User id must be 3-32 characters: letters, numbers, dot, dash or underscore."
    if len(password or "") < MIN_PASSWORD:
        return f"Password must be at least {MIN_PASSWORD} characters."
    if len(password) > MAX_PASSWORD:
        return f"Password must be at most {MAX_PASSWORD} characters."
    if normalise_user_id(user_id) == password.strip().lower():
        return "Password must not be the same as the user id."
    return None


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode()


def _key(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    pw = unicodedata.normalize("NFKC", password).encode("utf-8")
    return hashlib.scrypt(pw, salt=salt, n=n, r=r, p=p, dklen=32)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"scrypt${_N}${_R}${_P}${_b64(salt)}${_b64(_key(password, salt, _N, _R, _P))}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        candidate = _key(password, base64.b64decode(salt), int(n), int(r), int(p))
        return hmac.compare_digest(candidate, base64.b64decode(digest))
    except Exception:
        return False


# Checked when the user id does not exist, so a wrong id takes as long as a wrong password
DUMMY_HASH = hash_password("not-a-real-password")


def new_session_token() -> tuple[str, str]:
    """(token for the browser cookie, hash of it to store in the database)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
