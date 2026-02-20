import re
import secrets
import string

# 62-char alphabet: a-z A-Z 0-9
ALPHABET = string.ascii_letters + string.digits

# Short codes that are reserved by the application
RESERVED_CODES = {"docs", "redoc", "openapi", "auth", "urls", "analytics", "api", "health"}


def generate_short_code(length: int = 7) -> str:
    """Generate a cryptographically random URL-safe short code."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def is_valid_custom_code(code: str) -> bool:
    """
    Validate a custom short code.
    Rules: 3–20 characters, alphanumeric + hyphens, not reserved.
    """
    if code.lower() in RESERVED_CODES:
        return False
    return bool(re.match(r"^[a-zA-Z0-9-]{3,20}$", code))
