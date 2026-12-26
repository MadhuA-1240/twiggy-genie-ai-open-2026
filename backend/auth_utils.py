
import hashlib
import secrets
import hmac


# Secure password hashing
def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        310000
    ).hex()

    return f"{salt}${password_hash}"


# Verify password during login
def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, original_hash = stored_hash.split("$")

        password_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            310000
        ).hex()

        return hmac.compare_digest(
            password_hash,
            original_hash
        )

    except ValueError:
        return False


# Generate unique user ID
def create_user_id() -> str:
    return secrets.token_hex(16)


# Generate secure authentication token
def create_token() -> str:
    return secrets.token_urlsafe(32)
