from datetime import date
import jwt
from fastapi import APIRouter, Depends, Header, HTTPException
from .db import get_db
from .security import decode_token

router = APIRouter(prefix="/api/customer")


def current_customer(authorization: str = Header(default=""), db=Depends(get_db)):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please log in")
    try:
        claims = decode_token(authorization[7:])
    except jwt.PyJWTError:
        raise HTTPException(401, "Session expired, log in again")
    c = db.execute("SELECT * FROM customers WHERE id = ?", (claims.get("cust"),)).fetchone() if "cust" in claims else None
    if not c:
        raise HTTPException(401, "Please log in")
    return c


@router.get("/me")
def me(c=Depends(current_customer)):
    return {"name": f"{c['first_name']} {c['last_name'] or ''}".strip(), "mobile": c["mobile"], "area": c["area"], "pincode": c["pincode"]}


@router.get("/batteries")
def my_batteries(c=Depends(current_customer), db=Depends(get_db)):
    rows = db.execute(
        "SELECT r.serial_no, p.model_name, p.battery_type, r.vehicle_type, r.vehicle_number, r.warranty_start, r.warranty_end, "
        "d.name AS dealer_name, d.level AS dealer_level, d.code AS dealer_code, d.mobile AS dealer_mobile, d.address, d.pincode, d.latitude, d.longitude, pd.code AS mandal_code "
        "FROM battery_registrations r JOIN batteries b ON b.serial_no = r.serial_no JOIN products p ON p.id = b.product_id "
        "JOIN dealers d ON d.id = r.registered_by_dealer_id LEFT JOIN dealers pd ON pd.id = d.parent_id AND d.level = 'SUB' "
        "WHERE r.customer_id = ? ORDER BY r.id DESC", (c["id"],)).fetchall()
    out = []
    for r in rows:
        x = dict(r)
        # a sub dealer sale shows the Humsafar code and the mandal code; a mandal sale shows the mandal code
        x["codes"] = {"humsafar_code": r["dealer_code"], "mandal_code": r["mandal_code"]} if r["dealer_level"] == "SUB" else {"mandal_code": r["dealer_code"]}
        x["days_left"] = (date.fromisoformat(r["warranty_end"]) - date.today()).days
        out.append(x)
    return out
