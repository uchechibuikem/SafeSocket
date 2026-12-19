from pwdlib import PasswordHash

# Argon2-based secure password hashing
password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    """Convert a password into a secure hash."""
    return password_hash.hash(password)


def verify_password(
    plain_password: str,
    hashed_password: str
) -> bool:
    """Check a password against its stored hash."""
    return password_hash.verify(
        plain_password,
        hashed_password
    )
