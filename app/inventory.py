import re
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .db import get_db
from .deps import current_dealer

router = APIRouter(prefix="/api")
SERIAL_RE = re.compile(r"^[A-Z0-9-]{6,30}$")
LEVEL_LABEL = {"ADMIN": "Exide HQ", "STATE": "State dealer", "MANDAL": "Mandal dealer", "SUB": "Sub dealer", "SHOP": "Shop"}


def available(d):
    """SQL filter for the batteries this account can sell right now."""
    if d["level"] == "ADMIN":
        return "b.status = 'IN_FACTORY'", ()
    return "b.holder_dealer_id = ?", (d["id"],)


@router.get("/products")
def products(d=Depends(current_dealer), db=Depends(get_db)):
    return [dict(r) for r in db.execute(
        "SELECT id, model_name, battery_type, capacity_ah, mrp, gst_percent, warranty_months FROM products ORDER BY battery_type, model_name")]


@router.get("/factories")
def factories(d=Depends(current_dealer), db=Depends(get_db)):
    return [dict(r) for r in db.execute("SELECT id, name, location FROM factories ORDER BY name")]


@router.get("/stock")
def stock(d=Depends(current_dealer), db=Depends(get_db)):
    where, args = available(d)
    summary = [dict(r) for r in db.execute(
        f"SELECT p.id AS product_id, p.model_name, p.battery_type, COUNT(*) AS qty FROM batteries b "
        f"JOIN products p ON p.id = b.product_id WHERE {where} GROUP BY p.id ORDER BY p.battery_type, p.model_name", args)]
    serials = [dict(r) for r in db.execute(
        f"SELECT b.serial_no, p.model_name, b.manufactured_on FROM batteries b JOIN products p ON p.id = b.product_id "
        f"WHERE {where} ORDER BY b.serial_no LIMIT 500", args)]
    return {"summary": summary, "total": sum(s["qty"] for s in summary), "serials": serials}


@router.get("/stock/pick")
def pick(product_id: int, qty: int, exclude: str = "", d=Depends(current_dealer), db=Depends(get_db)):
    """Oldest manufactured first (FIFO). 'exclude' = serials already on the bill."""
    if not 1 <= qty <= 500:
        raise HTTPException(400, "Quantity must be between 1 and 500")
    skip = {s for s in exclude.upper().split(",") if s}
    where, args = available(d)
    rows = db.execute(
        f"SELECT b.serial_no FROM batteries b WHERE {where} AND b.product_id = ? ORDER BY b.manufactured_on, b.serial_no",
        (*args, product_id)).fetchall()
    free = [r["serial_no"] for r in rows if r["serial_no"] not in skip]
    if len(free) < qty:
        raise HTTPException(400, f"Only {len(free)} available in stock")
    return {"serials": free[:qty]}


class FactoryIn(BaseModel):
    product_id: int
    factory_id: int
    manufactured_on: str
    serials: list[str]


@router.post("/factory/batteries")
def add_factory_batteries(body: FactoryIn, d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] != "ADMIN":
        raise HTTPException(403, "Only Exide HQ can add factory stock")
    serials = list(dict.fromkeys(s.strip().upper() for s in body.serials if s.strip()))
    if not serials or len(serials) > 5000:
        raise HTTPException(400, "Add between 1 and 5000 serial numbers")
    bad = [s for s in serials if not SERIAL_RE.match(s)]
    if bad:
        raise HTTPException(400, f"Invalid serial format (use 6-30 letters, digits or hyphen): {', '.join(bad[:5])}")
    if not db.execute("SELECT 1 FROM products WHERE id = ?", (body.product_id,)).fetchone():
        raise HTTPException(400, "Unknown battery model")
    if not db.execute("SELECT 1 FROM factories WHERE id = ?", (body.factory_id,)).fetchone():
        raise HTTPException(400, "Unknown factory unit")
    marks = ",".join("?" * len(serials))
    dup = [r[0] for r in db.execute(f"SELECT serial_no FROM batteries WHERE serial_no IN ({marks})", serials)]
    if dup:
        raise HTTPException(409, f"Already exists: {', '.join(dup[:5])}" + (" ..." if len(dup) > 5 else ""))
    db.executemany("INSERT INTO batteries (serial_no, product_id, factory_id, manufactured_on) VALUES (?,?,?,?)",
                   [(s, body.product_id, body.factory_id, body.manufactured_on) for s in serials])
    db.commit()
    return {"added": len(serials)}


@router.get("/track/{serial}")
def track(serial: str, d=Depends(current_dealer), db=Depends(get_db)):
    serial = serial.strip().upper()
    b = db.execute("SELECT b.serial_no, b.status, b.manufactured_on, p.model_name, p.battery_type, f.name AS factory "
                   "FROM batteries b JOIN products p ON p.id = b.product_id JOIN factories f ON f.id = b.factory_id "
                   "WHERE b.serial_no = ?", (serial,)).fetchone()
    moves = db.execute(
        "SELECT m.moved_at, m.from_dealer_id, m.to_dealer_id, bl.bill_no, fd.name AS fname, fd.level AS flevel, "
        "td.name AS tname, td.level AS tlevel, td.code AS tcode, sh.name AS sname "
        "FROM battery_movements m LEFT JOIN dealers fd ON fd.id = m.from_dealer_id "
        "LEFT JOIN dealers td ON td.id = m.to_dealer_id LEFT JOIN shops sh ON sh.id = m.to_shop_id "
        "LEFT JOIN bills bl ON bl.id = m.bill_id WHERE m.serial_no = ? ORDER BY m.id", (serial,)).fetchall() if b else []
    involved = any(d["id"] in (m["from_dealer_id"], m["to_dealer_id"]) for m in moves)
    if not b or (d["level"] != "ADMIN" and not involved):
        raise HTTPException(404, "Serial number not found in your network")

    def party(name, level):   # sub dealers never see state/HQ identities
        if d["level"] == "SUB" and level in ("STATE", "ADMIN"):
            return {"name": "Exide supply chain", "level": ""}
        return {"name": name, "level": LEVEL_LABEL.get(level, "")}

    journey = []
    for m in moves:
        to = party(m["sname"], "SHOP") if m["sname"] else party(m["tname"], m["tlevel"])
        journey.append({"at": m["moved_at"], "bill_no": m["bill_no"], "from": party(m["fname"], m["flevel"]), "to": to})
    reg = db.execute("SELECT r.warranty_start, r.warranty_end, r.vehicle_type, r.vehicle_number, c.first_name, c.mobile, d2.name AS dealer "
                     "FROM battery_registrations r JOIN customers c ON c.id = r.customer_id JOIN dealers d2 ON d2.id = r.registered_by_dealer_id "
                     "WHERE r.serial_no = ?", (serial,)).fetchone()
    registration = None if not reg else {"customer": reg["first_name"], "mobile": "XXXXXX" + reg["mobile"][-4:], "vehicle_type": reg["vehicle_type"],
                                         "vehicle_number": reg["vehicle_number"], "warranty_start": reg["warranty_start"],
                                         "warranty_end": reg["warranty_end"], "registered_by": reg["dealer"]}
    return {"registration": registration, "serial": b["serial_no"], "model": b["model_name"], "type": b["battery_type"], "status": b["status"],
            "factory": b["factory"], "manufactured_on": b["manufactured_on"], "journey": journey}
