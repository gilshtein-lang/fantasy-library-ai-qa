import hashlib
import hmac
import os

_ITERATIONS = 200_000

# A fixed, valid-format hash with no real password behind it. AUTH-02: verify_password
# is run against this for an unknown login too, so login takes the same time whether
# or not the login exists, and a timing measurement can't be used to enumerate logins.
DUMMY_HASH = f"{'00' * 16}${'00' * 32}"


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return f"{salt.hex()}${digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    salt_hex, digest_hex = password_hash.split("$", 1)
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITERATIONS)
    return hmac.compare_digest(actual, expected)
