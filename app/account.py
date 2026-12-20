"""First-time dealer activation, forgot passkey (dealers and customers) and customer registration, all OTP verified."""
import re
import jwt
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from . import otp
from .db import get_db
from .security import create_setup_token, decode_setup_token, hash_password

router = APIRouter(prefix="/api/auth")
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{0,39}$")
PIN_RE = re.compile(r"^[1-9]\d{5}$")


def valid_passkey(passkey, confirm):
    if passkey != confirm:
        raise HTTPException(400, "Passkey and confirm passkey do not match")
    if len(passkey) < 8 or not re.search(r"[A-Za-z]", passkey) or not re.search(r"\d", passkey):
        raise HTTPException(400, "Passkey must be at least 8 characters with letters and numbers")


class OtpRequest(BaseModel):
    mobile: str
    purpose: str            # ACTIVATE (dealers, first time) or RESET (dealers and customers)


class OtpVerify(OtpRequest):
    otp: str


def find_account(db, mobile, purpose):
    if purpose not in ("ACTIVATE", "RESET"):
        raise HTTPException(400, "Invalid request")
    mobile = mobile.strip()
    if not re.fullmatch(r"\d{10}", mobile):
        raise HTTPException(400, "Enter a valid 10-digit mobile number")
    dealer = db.execute("SELECT d.id, d.name, d.code, d.level, d.owner_name, d.address, d.pincode, d.latitude, d.longitude, d.district, d.mandal, u.password_hash "
                        "FROM dealers d JOIN users u ON u.dealer_id = d.id WHERE d.mobile = ? AND d.status = 'ACTIVE'", (mobile,)).fetchone()
    if purpose == "ACTIVATE":
        if not dealer:
            raise HTTPException(404, "This number is not added yet. Sub dealers: ask your mandal dealer to add you first, then try again. Customers: use 'New customer? Register'")
        if dealer["password_hash"] is not None:
            raise HTTPException(400, "This account is already activated. Use 'Forgot passkey?'")
        return "dealer", dealer
    if dealer:
        if dealer["password_hash"] is None:
            raise HTTPException(400, "This account is not activated yet. Use 'First time? Activate account'")
        return "dealer", dealer
    cust = db.execute("SELECT id, password_hash FROM customers WHERE mobile = ?", (mobile,)).fetchone()
    if not cust or cust["password_hash"] is None:
        raise HTTPException(404, "This mobile number is not registered")
    return "customer", cust


@router.post("/otp/request")
def request_otp(body: OtpRequest, db=Depends(get_db)):
    find_account(db, body.mobile, body.purpose)
    return otp.issue(db, body.mobile.strip(), body.purpose)


@router.post("/otp/verify")
def verify_otp(body: OtpVerify, db=Depends(get_db)):
    kind, acc = find_account(db, body.mobile, body.purpose)
    otp.check(db, body.mobile.strip(), body.purpose, body.otp)
    out = {"setup_token": create_setup_token(acc["id"], body.purpose, kind)}
    if body.purpose == "ACTIVATE":     # prefill the first-time shop details form
        out["profile"] = {k: acc[k] for k in ("name", "code", "level", "owner_name", "address", "pincode", "latitude", "longitude")}
    return out


class PasskeySet(BaseModel):
    setup_token: str
    passkey: str
    confirm: str
    owner_name: str = ""
    shop_name: str = ""
    address: str = ""
    pincode: str = ""
    latitude: float | None = None
    longitude: float | None = None


@router.post("/passkey")
def set_passkey(body: PasskeySet, db=Depends(get_db)):
    try:
        claims = decode_setup_token(body.setup_token)
    except jwt.PyJWTError:
        raise HTTPException(401, "Verification expired. Start again")
    if claims.get("setup") not in ("ACTIVATE", "RESET") or "kind" not in claims:
        raise HTTPException(401, "Verification expired. Start again")
    valid_passkey(body.passkey, body.confirm)
    table, key = ("users", "dealer_id") if claims["kind"] == "dealer" else ("customers", "id")
    row = db.execute(f"SELECT id, password_hash FROM {table} WHERE {key} = ?", (claims["sub"],)).fetchone()
    if not row or (claims["setup"] == "ACTIVATE") != (row["password_hash"] is None):
        raise HTTPException(400, "This link is no longer valid. Start again")
    if claims["setup"] == "ACTIVATE":
        dealer = db.execute("SELECT level FROM dealers WHERE id = ?", (claims["sub"],)).fetchone()
        need = dealer["level"] in ("MANDAL", "SUB")          # mandal and sub dealers must give exact shop details and map location
        shop, owner, addr = body.shop_name.strip(), body.owner_name.strip(), body.address.strip()
        if need or shop:
            if not 2 <= len(shop) <= 80:
                raise HTTPException(400, "Enter the shop name")
        if need:
            if not NAME_RE.match(owner):
                raise HTTPException(400, "Enter the owner name using letters only")
            if len(addr) < 5:
                raise HTTPException(400, "Enter the full shop address")
            if not PIN_RE.match(body.pincode.strip()):
                raise HTTPException(400, "Enter a valid 6-digit pincode")
            if body.latitude is None or body.longitude is None or not (6 <= body.latitude <= 37.5 and 68 <= body.longitude <= 97.5):
                raise HTTPException(400, "Pin the shop location on the map (inside India)")
        db.execute("UPDATE dealers SET name = COALESCE(NULLIF(?, ''), name), owner_name = COALESCE(NULLIF(?, ''), owner_name), address = COALESCE(NULLIF(?, ''), address), "
                   "pincode = COALESCE(NULLIF(?, ''), pincode), latitude = COALESCE(?, latitude), longitude = COALESCE(?, longitude) WHERE id = ?",
                   (shop, owner, addr, body.pincode.strip(), body.latitude, body.longitude, claims["sub"]))
    db.execute(f"UPDATE {table} SET password_hash = ?, failed_attempts = 0, locked_until = 0 WHERE id = ?", (hash_password(body.passkey), row["id"]))
    db.commit()
    return {"message": "Passkey saved. You can log in now"}


# ---------- customer registration ----------
class MobileOnly(BaseModel):
    mobile: str


class CustomerVerify(MobileOnly):
    otp: str


class CustomerSignup(BaseModel):
    setup_token: str
    first_name: str
    last_name: str = ""
    area: str
    pincode: str
    passkey: str
    confirm: str


def signup_check(db, mobile):
    mobile = mobile.strip()
    if not MOBILE_RE.match(mobile):
        raise HTTPException(400, "Enter a valid 10-digit mobile number")
    if db.execute("SELECT 1 FROM dealers WHERE mobile = ?", (mobile,)).fetchone():
        raise HTTPException(400, "This number belongs to a dealer account. Dealers use 'First time? Activate account' or log in")
    cust = db.execute("SELECT password_hash FROM customers WHERE mobile = ?", (mobile,)).fetchone()
    if cust and cust["password_hash"] is not None:
        raise HTTPException(400, "This number is already registered. Log in, or use 'Forgot passkey?'")
    return mobile


@router.post("/customer/otp")
def customer_otp(body: MobileOnly, db=Depends(get_db)):
    return otp.issue(db, signup_check(db, body.mobile), "SIGNUP")


@router.post("/customer/verify")
def customer_verify(body: CustomerVerify, db=Depends(get_db)):
    mobile = signup_check(db, body.mobile)
    otp.check(db, mobile, "SIGNUP", body.otp)
    return {"setup_token": create_setup_token(mobile, "SIGNUP", "signup")}


@router.post("/customer/signup")
def customer_signup(body: CustomerSignup, db=Depends(get_db)):
    try:
        claims = decode_setup_token(body.setup_token)
    except jwt.PyJWTError:
        raise HTTPException(401, "Verification expired. Start again")
    if claims.get("setup") != "SIGNUP":
        raise HTTPException(401, "Verification expired. Start again")
    mobile = signup_check(db, claims["sub"])
    first, last, area = body.first_name.strip(), body.last_name.strip(), body.area.strip()
    if not NAME_RE.match(first) or (last and not NAME_RE.match(last)):
        raise HTTPException(400, "Enter your name using letters only")
    if not 2 <= len(area) <= 80:
        raise HTTPException(400, "Enter your area")
    if not PIN_RE.match(body.pincode.strip()):
        raise HTTPException(400, "Enter a valid 6-digit pincode")
    valid_passkey(body.passkey, body.confirm)
    existing = db.execute("SELECT id FROM customers WHERE mobile = ?", (mobile,)).fetchone()   # created earlier when a dealer registered a battery
    if existing:
        db.execute("UPDATE customers SET first_name = ?, last_name = ?, area = ?, pincode = ?, password_hash = ? WHERE id = ?",
                   (first, last, area, body.pincode.strip(), hash_password(body.passkey), existing["id"]))
    else:
        db.execute("INSERT INTO customers (first_name, last_name, mobile, area, pincode, password_hash) VALUES (?,?,?,?,?,?)",
                   (first, last, mobile, area, body.pincode.strip(), hash_password(body.passkey)))
    db.commit()
    return {"message": "Registered. You can log in now"}
