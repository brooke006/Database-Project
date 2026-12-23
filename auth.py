"""Password hashing shared by the web app and local reporting tools."""

from werkzeug.security import check_password_hash, generate_password_hash

# PBKDF2-SHA256 is also supported by the Java standard library.
METHOD = "pbkdf2:sha256:600000"


def hash_password(password):
    if not 12 <= len(password) <= 256:
        raise ValueError("Choose a password with 12–256 characters.")
    return generate_password_hash(password, method=METHOD)


def verify_password(stored_hash, password):
    if not stored_hash or not stored_hash.startswith(METHOD + "$"):
        # Never treat a legacy plaintext password as a valid credential.
        return False
    try:
        return check_password_hash(stored_hash, password)
    except ValueError:
        return False
