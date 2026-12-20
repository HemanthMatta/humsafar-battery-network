import re, time
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from . import account, billing, customer, inventory, members, points, programme, registration, rewards
from .db import get_db
from .deps import current_dealer
from .security import create_customer_token, create_token, verify_password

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
            "district": d["district"], "mandal": d["mandal"], "codes": visible_codes(db, d),
            "owner_name": d["owner_name"], "address": d["address"], "pincode": d["pincode"], "latitude": d["latitude"], "longitude": d["longitude"]}


def guard(db, table, row, passkey):
    """Checks passkey with lockout. Works for dealer users and customers (same columns)."""
    if row["password_hash"] is None:
        raise HTTPException(403, "Account not activated yet. Use 'First time? Activate account'")
    if row["locked_until"] > time.time():
        raise HTTPException(423, "Too many wrong attempts. Try again in 15 minutes")
    if not verify_password(passkey, row["password_hash"]):
        attempts = row["failed_attempts"] + 1
        locked = int(time.time()) + LOCK_SECONDS if attempts >= MAX_ATTEMPTS else 0
        db.execute(f"UPDATE {table} SET failed_attempts = ?, locked_until = ? WHERE id = ?", (0 if locked else attempts, locked, row["id"]))
        db.commit()
        raise HTTPException(401, "Wrong passkey")
    db.execute(f"UPDATE {table} SET failed_attempts = 0, locked_until = 0 WHERE id = ?", (row["id"],))
    db.commit()


@app.post("/api/auth/login")
def login(body: LoginIn, db=Depends(get_db)):
    d = find_dealer(db, body.mobile)
    if d:
        user = db.execute("SELECT * FROM users WHERE dealer_id = ?", (d["id"],)).fetchone()
        guard(db, "users", user, body.passkey)
        db.execute("UPDATE users SET last_login = CURRENT_TIMESTAMP WHERE id = ?", (user["id"],))
        db.commit()
        return {"token": create_token(d["id"], d["level"]), "profile": profile(db, d)}
    mobile = body.mobile.strip()
    cust = db.execute("SELECT * FROM customers WHERE mobile = ?", (mobile,)).fetchone() if re.fullmatch(r"\d{10}", mobile) else None
    if not cust:
        raise HTTPException(401, "This mobile number is not registered")
    guard(db, "customers", cust, body.passkey)
    name = f"{cust['first_name']} {cust['last_name'] or ''}".strip()
    return {"token": create_customer_token(cust["id"]), "profile": {"level": "CUSTOMER", "name": name, "mobile": mobile}}


@app.get("/api/me")
def me(d=Depends(current_dealer), db=Depends(get_db)):
    return profile(db, d)


@app.get("/api/network")
def network(d=Depends(current_dealer), db=Depends(get_db)):
    """Who each role may see. State -> mandal dealers only. Mandal -> sub dealers + shops. Sub -> own shops."""
    def rows(sql, *args):
        return [dict(r) for r in db.execute(sql, args).fetchall()]

    if d["level"] == "ADMIN":
        return {"dealers": rows("SELECT d.id, d.name, d.level, d.code, d.mobile, (u.password_hash IS NOT NULL) AS activated FROM dealers d JOIN users u ON u.dealer_id = d.id WHERE d.level = 'STATE'"), "shops": []}
    if d["level"] == "STATE":
        return {"dealers": rows("SELECT d.id, d.name, d.level, d.code, d.mobile, d.mandal, (u.password_hash IS NOT NULL) AS activated FROM dealers d JOIN users u ON u.dealer_id = d.id WHERE d.parent_id = ?", d["id"]),
                "shops": []}
    shops = rows("SELECT id, name, owner_name, mobile FROM shops WHERE parent_dealer_id = ?", d["id"])
    subs = rows("SELECT d.id, d.name, d.level, d.code, d.mobile, (u.password_hash IS NOT NULL) AS activated FROM dealers d JOIN users u ON u.dealer_id = d.id WHERE d.parent_id = ?", d["id"]) \
        if d["level"] == "MANDAL" else []
    return {"dealers": subs, "shops": shops}


app.include_router(inventory.router)
app.include_router(billing.router)
app.include_router(account.router)
app.include_router(members.router)
app.include_router(customer.router)
app.include_router(registration.router)
app.include_router(points.router)
app.include_router(programme.router)
app.include_router(rewards.router)
app.mount("/app", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="web")


@app.get("/")
def root():
    return RedirectResponse("/app/")
