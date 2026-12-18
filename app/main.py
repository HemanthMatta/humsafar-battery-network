import re, time
from pathlib import Path
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import jwt

from .db import get_db
from .security import create_token, decode_token, verify_password

app = FastAPI(title="Humsafar Battery Network API", version="0.1.0")
MAX_ATTEMPTS, LOCK_SECONDS = 5, 15 * 60


class LoginIn(BaseModel):
    mobile: str       # registered 10-digit mobile number
    passkey: str


def find_dealer(db, mobile: str):
    mobile = mobile.strip()
    if not re.fullmatch(r"\d{10}", mobile):
        return None
    return db.execute("SELECT * FROM dealers WHERE mobile = ?", (mobile,)).fetchone()


def visible_codes(db, d) -> dict:
    """Sub dealer sees Humsafar + mandal code. Mandal sees own code. State code never reaches lower levels."""
    if d["level"] == "SUB":
        parent = db.execute("SELECT code FROM dealers WHERE id = ?", (d["parent_id"],)).fetchone()
        return {"humsafar_code": d["code"], "mandal_code": parent["code"]}
    if d["level"] == "MANDAL":
        return {"mandal_code": d["code"]}
    if d["level"] == "STATE":
        return {"state_code": d["code"]}
    return {}


def profile(db, d) -> dict:
    return {"id": d["id"], "name": d["name"], "level": d["level"], "mobile": d["mobile"],
            "district": d["district"], "mandal": d["mandal"], "codes": visible_codes(db, d)}


def current_dealer(authorization: str = Header(default=""), db=Depends(get_db)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please log in")
    try:
        claims = decode_token(authorization[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, log in again")
    d = db.execute("SELECT * FROM dealers WHERE id = ? AND status = 'ACTIVE'", (claims["sub"],)).fetchone()
    if not d:
        raise HTTPException(401, "Account not active")
    return d


@app.post("/api/auth/login")
def login(body: LoginIn, db=Depends(get_db)):
    d = find_dealer(db, body.mobile)
    user = db.execute("SELECT * FROM users WHERE dealer_id = ?", (d["id"],)).fetchone() if d else None
    if not d or not user:
        raise HTTPException(401, "This mobile number is not registered")
    if user["locked_until"] > time.time():
        raise HTTPException(423, "Too many wrong attempts. Try again in 15 minutes")
    if not verify_password(body.passkey, user["password_hash"]):
        attempts = user["failed_attempts"] + 1
        locked = int(time.time()) + LOCK_SECONDS if attempts >= MAX_ATTEMPTS else 0
        db.execute("UPDATE users SET failed_attempts = ?, locked_until = ? WHERE id = ?",
                   (0 if locked else attempts, locked, user["id"]))
        db.commit()
        raise HTTPException(401, "Wrong passkey")
    db.execute("UPDATE users SET failed_attempts = 0, locked_until = 0, last_login = CURRENT_TIMESTAMP WHERE id = ?",
               (user["id"],))
    db.commit()
    return {"token": create_token(d["id"], d["level"]), "profile": profile(db, d)}


@app.get("/api/me")
def me(d=Depends(current_dealer), db=Depends(get_db)):
    return profile(db, d)


@app.get("/api/network")
def network(d=Depends(current_dealer), db=Depends(get_db)):
    """Who each role may see. State -> mandal dealers only. Mandal -> sub dealers + shops. Sub -> own shops."""
    def rows(sql, *args):
        return [dict(r) for r in db.execute(sql, args).fetchall()]

    if d["level"] == "ADMIN":
        return {"dealers": rows("SELECT id, name, level, code, mobile FROM dealers WHERE level = 'STATE'"), "shops": []}
    if d["level"] == "STATE":
        return {"dealers": rows("SELECT id, name, level, code, mobile, mandal FROM dealers WHERE parent_id = ?", d["id"]),
                "shops": []}
    shops = rows("SELECT id, name, owner_name, mobile FROM shops WHERE parent_dealer_id = ?", d["id"])
    subs = rows("SELECT id, name, level, code, mobile FROM dealers WHERE parent_id = ?", d["id"]) \
        if d["level"] == "MANDAL" else []
    return {"dealers": subs, "shops": shops}


app.mount("/app", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="web")


@app.get("/")
def root():
    return RedirectResponse("/app/")
