"""Add child dealers and shops from inside the app. New dealers start un-activated and set their own passkey by OTP."""
import re, secrets, sqlite3
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .db import get_db
from .deps import current_dealer

router = APIRouter(prefix="/api/members")
CHILD_LEVEL = {"ADMIN": "STATE", "STATE": "MANDAL", "MANDAL": "SUB"}
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
GSTIN_RE = re.compile(r"^\d{2}[A-Z]{5}\d{4}[A-Z][A-Z\d]Z[A-Z\d]$")


class DealerIn(BaseModel):
    name: str
    owner_name: str = ""
    mobile: str
    state_short: str = ""      # only when Exide HQ adds a state dealer, e.g. TS, AP
    district: str = ""
    mandal: str = ""
    gstin: str = ""
    address: str = ""


class ShopIn(BaseModel):
    name: str
    owner_name: str = ""
    mobile: str = ""
    address: str = ""


def new_code(db, level, state_short):
    if level == "STATE":
        short = state_short.strip().upper()
        if not re.fullmatch(r"[A-Z]{2}", short):
            raise HTTPException(400, "Enter the 2-letter state short code, for example TS or AP")
        n = db.execute("SELECT COUNT(*) FROM dealers WHERE code LIKE ?", (f"ST-{short}-%",)).fetchone()[0] + 1
        return f"ST-{short}-{n:02d}"
    low, span = (40000, 10000) if level == "MANDAL" else (900000, 100000)   # mandal: 4xxxx, sub dealer (Humsafar): 9xxxxx
    for _ in range(50):
        code = str(low + secrets.randbelow(span))
        if not db.execute("SELECT 1 FROM dealers WHERE code = ?", (code,)).fetchone():
            return code
    raise HTTPException(500, "Could not generate a code, try again")


@router.post("/dealers")
def add_dealer(body: DealerIn, d=Depends(current_dealer), db=Depends(get_db)):
    level = CHILD_LEVEL.get(d["level"])
    if not level:
        raise HTTPException(403, "Your account cannot add dealers")
    name, mobile, gstin = body.name.strip(), body.mobile.strip(), body.gstin.strip().upper()
    if not 2 <= len(name) <= 60:
        raise HTTPException(400, "Enter the dealer name")
    if not MOBILE_RE.match(mobile):
        raise HTTPException(400, "Enter a valid 10-digit mobile number")
    if gstin and not GSTIN_RE.match(gstin):
        raise HTTPException(400, "GSTIN format is not valid")
    db.execute("BEGIN IMMEDIATE")
    try:
        code = new_code(db, level, body.state_short)
        cur = db.execute("INSERT INTO dealers (name, owner_name, level, code, parent_id, mobile, gstin, district, mandal, address) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (name, body.owner_name.strip() or None, level, code, d["id"], mobile, gstin or None, body.district.strip() or None, body.mandal.strip() or None, body.address.strip() or None))
        db.execute("INSERT INTO users (dealer_id, password_hash) VALUES (?, NULL)", (cur.lastrowid,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise HTTPException(409, "This mobile number is already registered to another dealer")
    except Exception:
        db.rollback()
        raise
    return {"id": cur.lastrowid, "name": name, "level": level, "code": code, "mobile": mobile}


@router.post("/shops")
def add_shop(body: ShopIn, d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] not in ("MANDAL", "SUB"):
        raise HTTPException(403, "Only mandal and sub dealers can add shops")
    name, mobile = body.name.strip(), body.mobile.strip()
    if not 2 <= len(name) <= 60:
        raise HTTPException(400, "Enter the shop name")
    if mobile and not MOBILE_RE.match(mobile):
        raise HTTPException(400, "Enter a valid 10-digit mobile number or leave it empty")
    cur = db.execute("INSERT INTO shops (name, owner_name, mobile, address, parent_dealer_id) VALUES (?,?,?,?,?)",
                     (name, body.owner_name.strip() or None, mobile or None, body.address.strip() or None, d["id"]))
    db.commit()
    return {"id": cur.lastrowid, "name": name}
