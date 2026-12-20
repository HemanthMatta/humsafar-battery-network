import jwt
from fastapi import Depends, Header, HTTPException
from .db import get_db
from .security import decode_token


def current_dealer(authorization: str = Header(default=""), db=Depends(get_db)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please log in")
    try:
        claims = decode_token(authorization[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, log in again")
    if "level" not in claims:
        raise HTTPException(401, "Please log in")
    d = db.execute("SELECT * FROM dealers WHERE id = ? AND status = 'ACTIVE'", (claims["sub"],)).fetchone()
    if not d:
        raise HTTPException(401, "Account not active")
    return d
