import hashlib, hmac, os, secrets, time
import jwt

SECRET = os.getenv("HUMSAFAR_SECRET", "dev-secret-key-change-in-production-32bytes-min")
TOKEN_HOURS = 8


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return f"{salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    salt, digest = stored.split("$")
    check = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000).hex()
    return hmac.compare_digest(check, digest)


def create_token(dealer_id: int, level: str) -> str:
    payload = {"sub": str(dealer_id), "level": level, "exp": int(time.time()) + TOKEN_HOURS * 3600}
    return jwt.encode(payload, SECRET, algorithm="HS256")


def decode_token(token: str) -> dict:
    return jwt.decode(token, SECRET, algorithms=["HS256"])
