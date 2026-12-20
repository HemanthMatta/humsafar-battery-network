"""Customer battery registration: only mandal/sub dealers, OTP verified on the customer's mobile."""
import calendar, re
from datetime import date, datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from . import otp
from .billing import next_bill_no
from .db import get_db
from .deps import current_dealer
from .points import rule_map
from .programme import credit_bonus

router = APIRouter(prefix="/api/registrations")
VEHICLES = {"BIKE", "CAR", "BUS", "LORRY", "OTHER"}
VEHICLE_RE = re.compile(r"^[A-Z]{2}\d{2}[A-Z]{1,3}\d{4}$")
MOBILE_RE = re.compile(r"^[6-9]\d{9}$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .'-]{0,39}$")


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def require_dealer(d):
    if d["level"] not in ("MANDAL", "SUB"):
        raise HTTPException(403, "Only mandal and sub dealers can register batteries")


def battery_for(db, d, serial):
    b = db.execute("SELECT b.serial_no, b.status, b.holder_dealer_id, b.holder_shop_id, b.manufactured_on, p.model_name, p.battery_type, "
                   "p.warranty_months, p.mrp, p.gst_percent FROM batteries b JOIN products p ON p.id = b.product_id WHERE b.serial_no = ?",
                   (serial.strip().upper(),)).fetchone()
    if not b:
        raise HTTPException(404, "Serial number not found")
    if b["status"] == "REGISTERED":
        raise HTTPException(409, "This battery is already registered")
    in_shop = b["holder_shop_id"] and db.execute("SELECT 1 FROM shops WHERE id = ? AND parent_dealer_id = ?", (b["holder_shop_id"], d["id"])).fetchone()
    if b["holder_dealer_id"] != d["id"] and not in_shop:
        raise HTTPException(403, "This battery is not in your stock or with your shops")
    return b


@router.get("/check/{serial}")
def check(serial: str, d=Depends(current_dealer), db=Depends(get_db)):
    require_dealer(d)
    b = battery_for(db, d, serial)
    return {"serial": b["serial_no"], "model": b["model_name"], "type": b["battery_type"], "warranty_months": b["warranty_months"],
            "needs_vehicle": b["battery_type"] != "INVERTER", "manufactured_on": b["manufactured_on"]}


class MobileIn(BaseModel):
    mobile: str


@router.post("/otp")
def send_otp(body: MobileIn, d=Depends(current_dealer), db=Depends(get_db)):
    require_dealer(d)
    if not MOBILE_RE.match(body.mobile.strip()):
        raise HTTPException(400, "Enter a valid 10-digit customer mobile number")
    return otp.issue(db, body.mobile.strip(), "REGISTRATION")


class RegIn(BaseModel):
    serial: str
    first_name: str
    last_name: str = ""
    mobile: str
    purchase_date: str
    vehicle_type: str | None = None
    vehicle_number: str | None = None
    otp: str


@router.post("")
def register(body: RegIn, d=Depends(current_dealer), db=Depends(get_db)):
    require_dealer(d)
    b = battery_for(db, d, body.serial)
    first, last, mobile = body.first_name.strip(), body.last_name.strip(), body.mobile.strip()
    if not NAME_RE.match(first) or (last and not NAME_RE.match(last)):
        raise HTTPException(400, "Enter the customer's name using letters only")
    if not MOBILE_RE.match(mobile):
        raise HTTPException(400, "Enter a valid 10-digit customer mobile number")
    try:
        start = date.fromisoformat(body.purchase_date)
    except ValueError:
        raise HTTPException(400, "Enter a valid purchase date")
    if start > date.today() or start < date.fromisoformat(b["manufactured_on"]):
        raise HTTPException(400, "Purchase date cannot be in the future or before the manufacturing date")
    vtype = vnum = None
    if b["battery_type"] != "INVERTER":          # inverter batteries have no vehicle
        vtype = (body.vehicle_type or "").upper()
        vnum = re.sub(r"[\s-]", "", (body.vehicle_number or "").upper())
        if vtype not in VEHICLES:
            raise HTTPException(400, "Select the vehicle type")
        if not VEHICLE_RE.match(vnum):
            raise HTTPException(400, "Enter the vehicle number like TS09AB1234")
    otp.check(db, mobile, "REGISTRATION", body.otp)

    now = datetime.now()
    stamp = now.strftime("%Y-%m-%d %H:%M:%S")
    end = add_months(start, b["warranty_months"])
    db.execute("BEGIN IMMEDIATE")
    try:
        b = battery_for(db, d, body.serial)       # re-check inside the transaction
        cust = db.execute("SELECT id FROM customers WHERE mobile = ?", (mobile,)).fetchone()
        cid = cust["id"] if cust else db.execute("INSERT INTO customers (first_name, last_name, mobile) VALUES (?,?,?)", (first, last, mobile)).lastrowid
        mrp, gst_pct = b["mrp"], b["gst_percent"]
        taxable = round(mrp / (1 + gst_pct / 100), 2)               # MRP includes GST
        bill_no = next_bill_no(db, d, stamp[:4])
        bill_id = db.execute("INSERT INTO bills (bill_no, seller_dealer_id, buyer_type, customer_id, bill_date, subtotal, gst_total, total) "
                             "VALUES (?,?,'CUSTOMER',?,?,?,?,?)", (bill_no, d["id"], cid, stamp, taxable, round(mrp - taxable, 2), mrp)).lastrowid
        db.execute("INSERT INTO bill_items (bill_id, serial_no, price, gst_amount, total) VALUES (?,?,?,?,?)",
                   (bill_id, b["serial_no"], taxable, round(mrp - taxable, 2), mrp))
        db.execute("INSERT INTO battery_registrations (serial_no, customer_id, registered_by_dealer_id, via_shop_id, vehicle_type, vehicle_number, "
                   "warranty_start, warranty_end, otp_verified_at, bill_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (b["serial_no"], cid, d["id"], b["holder_shop_id"], vtype, vnum, start.isoformat(), end.isoformat(), stamp, bill_id))
        db.execute("UPDATE batteries SET status = 'REGISTERED', holder_dealer_id = NULL, holder_shop_id = NULL WHERE serial_no = ?", (b["serial_no"],))
        pts = rule_map(db).get((d["level"], "REGISTRATION", b["battery_type"]), 0)     # registration points go to the registering dealer
        if pts:
            db.execute("INSERT OR IGNORE INTO points_ledger (dealer_id, serial_no, event, points, created_at) VALUES (?,?,'REGISTRATION',?,?)",
                       (d["id"], b["serial_no"], pts, stamp))
            credit_bonus(db, d["id"], d["level"], pts, stamp)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"serial": b["serial_no"], "bill_id": bill_id, "bill_no": bill_no, "warranty_start": start.isoformat(), "warranty_end": end.isoformat(), "points": pts}


@router.get("")
def my_registrations(d=Depends(current_dealer), db=Depends(get_db)):
    require_dealer(d)
    return [dict(r) for r in db.execute(
        "SELECT r.serial_no, r.bill_id, p.model_name, c.first_name, c.last_name, c.mobile, r.vehicle_type, r.vehicle_number, r.warranty_end "
        "FROM battery_registrations r JOIN batteries b ON b.serial_no = r.serial_no JOIN products p ON p.id = b.product_id "
        "JOIN customers c ON c.id = r.customer_id WHERE r.registered_by_dealer_id = ? ORDER BY r.id DESC LIMIT 200", (d["id"],))]
