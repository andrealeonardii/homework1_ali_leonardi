from hashlib import scrypt, sha256
from secrets import compare_digest, token_bytes, token_urlsafe


def password_digest(password, salt):
    return scrypt(password.encode(), salt=salt, n=2**14, r=8, p=5)


def hash_password(password):
    salt = token_bytes(16)
    return f"{salt.hex()}:{password_digest(password, salt).hex()}"


def password_matches(password, stored):
    if stored is None:
        # Take the same hashing path for unknown accounts.
        password_digest(password, bytes(16))
        return False
    salt, digest = stored.split(":", 1)
    return compare_digest(password_digest(password, bytes.fromhex(salt)), bytes.fromhex(digest))


def new_session_token():
    return token_urlsafe(32)


def session_digest(token):
    return sha256(token.encode()).hexdigest()
