"""Password hashing and verification utilities."""

from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Optional

from .constants import PBKDF2_ITERATIONS


def hash_password(password: str, salt: Optional[bytes] = None) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    effective_salt = salt if salt is not None else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        effective_salt,
        PBKDF2_ITERATIONS,
    )
    return f"{effective_salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash string."""
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
        candidate_digest = hash_password(
            password,
            bytes.fromhex(salt_hex),
        ).split("$", 1)[1]
        return hmac.compare_digest(candidate_digest, digest_hex)
    except (ValueError, TypeError):
        return False
