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


def create_setup_token(subject: str, purpose: str, kind: str = "dealer") -> str:
    """Short-lived token that only allows setting a passkey (never accepted as a login session)."""
    payload = {"sub": str(subject), "setup": purpose, "kind": kind, "exp": int(time.time()) + 600}
    return jwt.encode(payload, SECRET, algorithm="HS256")


def decode_setup_token(token: str) -> dict:
    claims = jwt.decode(token, SECRET, algorithms=["HS256"])
    if "setup" not in claims:
        raise jwt.InvalidTokenError("not a setup token")
    return claims


def create_customer_token(customer_id: int) -> str:
    return jwt.encode({"cust": str(customer_id), "exp": int(time.time()) + TOKEN_HOURS * 3600}, SECRET, algorithm="HS256")
