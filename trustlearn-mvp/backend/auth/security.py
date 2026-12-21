"""Cryptographic password hashing and session token utilities (stdlib-only)."""

import hashlib
import hmac
import os
import secrets

PBKDF2_ALGORITHM = "sha256"
PBKDF2_ITERATIONS = 310_000
SALT_BYTES = 16

SESSION_COOKIE_NAME = "trustlearn_session"
CSRF_HEADER_NAME = "X-CSRF-Token"
DEFAULT_SESSION_TTL_MINUTES = 480
COOKIE_SAMESITE_ENV_VAR = "TRUSTLEARN_COOKIE_SAMESITE"
ALLOWED_COOKIE_SAMESITE = frozenset({"lax", "strict", "none"})


def get_session_ttl_minutes() -> int:
    """Return configured session lifetime in minutes."""
    raw = os.getenv("TRUSTLEARN_SESSION_TTL_MINUTES", str(DEFAULT_SESSION_TTL_MINUTES))
    try:
        val = int(raw)
        return val if val > 0 else DEFAULT_SESSION_TTL_MINUTES
    except ValueError:
        return DEFAULT_SESSION_TTL_MINUTES


def is_cookie_secure() -> bool:
    """Return whether Secure cookie attribute should be enabled."""
    return os.getenv("TRUSTLEARN_COOKIE_SECURE", "false").strip().lower() in {"1", "true", "yes"}


def get_cookie_samesite() -> str:
    """Return validated SameSite attribute for the session cookie.

    Reads TRUSTLEARN_COOKIE_SAMESITE (defaults to "lax"). Allows only "lax",
    "strict", and "none". Rejects "none" unless TRUSTLEARN_COOKIE_SECURE=true.
    """
    raw = os.getenv(COOKIE_SAMESITE_ENV_VAR, "lax").strip().lower()
    value = raw or "lax"
    if value not in ALLOWED_COOKIE_SAMESITE:
        raise ValueError(
            f"Invalid {COOKIE_SAMESITE_ENV_VAR} value '{raw}'. "
            "Allowed values are: 'lax', 'strict', 'none'."
        )
    if value == "none" and not is_cookie_secure():
        raise ValueError(
            f"{COOKIE_SAMESITE_ENV_VAR}='none' requires TRUSTLEARN_COOKIE_SECURE=true."
        )
    return value


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random salt."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    salt = secrets.token_bytes(SALT_BYTES)
    derived = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${derived.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    if not password or not stored_hash:
        return False
    try:
        scheme, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False

    derived = hashlib.pbkdf2_hmac(
        PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(derived, expected)


def generate_session_token() -> str:
    """Generate a high-entropy, URL-safe opaque session token."""
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    """Generate a high-entropy, URL-safe CSRF token bound to a session."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Hash a raw session token with SHA-256 before database storage/lookup."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
