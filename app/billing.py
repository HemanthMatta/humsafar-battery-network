from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .db import get_db
from .deps import current_dealer
from .points import rule_map
from .programme import active_scheme, credit_bonus

router = APIRouter(prefix="/api/bills")
PRICE_FACTOR = {"ADMIN": 0.70, "STATE": 0.78, "MANDAL": 0.85, "SUB": 0.92}   # demo price list: share of MRP by seller level
STATUS_FOR = {"STATE": "WITH_STATE", "MANDAL": "WITH_MANDAL", "SUB": "WITH_SUB"}


def buyers_for(db, d):
    """Connection rules: HQ->State, State->Mandal, Mandal->Sub dealers + own shops, Sub->own shops."""
    out = []
    if d["level"] == "ADMIN":
        rows = db.execute("SELECT id, name, code, level FROM dealers WHERE level = 'STATE' ORDER BY name").fetchall()
    elif d["level"] in ("STATE", "MANDAL"):
        rows = db.execute("SELECT id, name, code, level FROM dealers WHERE parent_id = ? ORDER BY name", (d["id"],)).fetchall()
    else:
        rows = []
    out += [{"type": "DEALER", "id": r["id"], "name": r["name"], "code": r["code"], "level": r["level"], "scheme": active_scheme(db, r["level"])} for r in rows]
    if d["level"] in ("MANDAL", "SUB"):
        for r in db.execute("SELECT id, name FROM shops WHERE parent_dealer_id = ? ORDER BY name", (d["id"],)):
            out.append({"type": "SHOP", "id": r["id"], "name": r["name"], "code": None, "level": "SHOP"})
    return out


def next_bill_no(db, d, year):
    base = {"ADMIN": "HQ", "STATE": d["code"], "MANDAL": "MD" + d["code"], "SUB": "SD" + d["code"]}[d["level"]]
    seq = db.execute("SELECT COUNT(*) FROM bills WHERE seller_dealer_id = ? AND substr(bill_date, 1, 4) = ?",
                     (d["id"], year)).fetchone()[0] + 1
    return f"{base}-{year}-{seq:04d}"


@router.get("/buyers")
def buyers(d=Depends(current_dealer), db=Depends(get_db)):
    return buyers_for(db, d)


class BillIn(BaseModel):
    buyer_type: str
    buyer_id: int
    serials: list[str]


@router.post("")
def create_bill(body: BillIn, d=Depends(current_dealer), db=Depends(get_db)):
    buyer = next((b for b in buyers_for(db, d) if b["type"] == body.buyer_type and b["id"] == body.buyer_id), None)
    if not buyer:
        raise HTTPException(403, "You are not allowed to sell to this buyer")
    serials = list(dict.fromkeys(s.strip().upper() for s in body.serials if s.strip()))
    if not serials or len(serials) > 500:
        raise HTTPException(400, "Add between 1 and 500 batteries to the bill")
    now = datetime.now()
    stamp, year = now.strftime("%Y-%m-%d %H:%M:%S"), now.strftime("%Y")
    db.execute("BEGIN IMMEDIATE")
    try:
        marks = ",".join("?" * len(serials))
        found = {r["serial_no"]: r for r in db.execute(
            f"SELECT b.serial_no, b.status, b.holder_dealer_id, p.mrp, p.gst_percent, p.battery_type, p.id AS product_id FROM batteries b "
            f"JOIN products p ON p.id = b.product_id WHERE b.serial_no IN ({marks})", serials)}

        def owned(r):
            return r["status"] == "IN_FACTORY" if d["level"] == "ADMIN" else r["holder_dealer_id"] == d["id"]

        bad = [s for s in serials if s not in found or not owned(found[s])]
        if bad:
            raise HTTPException(400, f"Not in your stock: {', '.join(bad[:5])}" + (" ..." if len(bad) > 5 else ""))

        is_dealer = buyer["type"] == "DEALER"
        scheme = active_scheme(db, buyer["level"]) if is_dealer else None     # e.g. 15+1: in every 16 of one model, 1 is free
        free = set()
        if scheme:
            block, by_model = scheme["buy_qty"] + scheme["free_qty"], {}
            for s_no in serials:
                by_model.setdefault(found[s_no]["product_id"], []).append(s_no)
            for group in by_model.values():
                n_free = (len(group) // block) * scheme["free_qty"]
                free.update(group[len(group) - n_free:])
        items, subtotal, gst_total = [], 0.0, 0.0
        for s_no in serials:
            r = found[s_no]
            price = 0.0 if s_no in free else round(r["mrp"] * PRICE_FACTOR[d["level"]], 2)
            gst = round(price * r["gst_percent"] / 100, 2)
            items.append((s_no, price, gst, round(price + gst, 2), scheme["name"] if s_no in free else None))
            subtotal, gst_total = subtotal + price, gst_total + gst

        bill_no = next_bill_no(db, d, year)
        is_dealer = buyer["type"] == "DEALER"
        cur = db.execute(
            "INSERT INTO bills (bill_no, seller_dealer_id, buyer_type, buyer_dealer_id, buyer_shop_id, bill_date, subtotal, gst_total, total) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (bill_no, d["id"], buyer["type"], buyer["id"] if is_dealer else None, None if is_dealer else buyer["id"],
             stamp, round(subtotal, 2), round(gst_total, 2), round(subtotal + gst_total, 2)))
        bill_id = cur.lastrowid
        db.executemany("INSERT INTO bill_items (bill_id, serial_no, price, gst_amount, total, scheme_name) VALUES (?,?,?,?,?,?)",
                       [(bill_id, *i) for i in items])
        status = STATUS_FOR[buyer["level"]] if is_dealer else "WITH_SHOP"
        for s in serials:
            db.execute("UPDATE batteries SET status = ?, holder_dealer_id = ?, holder_shop_id = ? WHERE serial_no = ?",
                       (status, buyer["id"] if is_dealer else None, None if is_dealer else buyer["id"], s))
            db.execute("INSERT INTO battery_movements (serial_no, from_dealer_id, to_dealer_id, to_shop_id, bill_id, moved_at) VALUES (?,?,?,?,?,?)",
                       (s, d["id"], buyer["id"] if is_dealer else None, None if is_dealer else buyer["id"], bill_id, stamp))
        if is_dealer:                      # purchase points go to the buying dealer, by battery type
            rules, base = rule_map(db), 0
            for s_no in serials:
                pts = rules.get((buyer["level"], "PURCHASE", found[s_no]["battery_type"]), 0)
                if pts:
                    base += pts
                    db.execute("INSERT OR IGNORE INTO points_ledger (dealer_id, serial_no, event, points, created_at) VALUES (?,?,'PURCHASE',?,?)",
                               (buyer["id"], s_no, pts, stamp))
            credit_bonus(db, buyer["id"], buyer["level"], base, stamp)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"id": bill_id, "bill_no": bill_no, "qty": len(serials), "total": round(subtotal + gst_total, 2)}


@router.get("")
def list_bills(d=Depends(current_dealer), db=Depends(get_db)):
    rows = db.execute(
        "SELECT b.id, b.bill_no, b.bill_date, b.total, "
        "CASE WHEN b.seller_dealer_id = :me THEN 'SALE' ELSE 'PURCHASE' END AS direction, "
        "sd.name AS seller_name, COALESCE(bd.name, sh.name, TRIM(cu.first_name || ' ' || COALESCE(cu.last_name, ''))) AS buyer_name, "
        "(SELECT COUNT(*) FROM bill_items i WHERE i.bill_id = b.id) AS qty "
        "FROM bills b LEFT JOIN dealers sd ON sd.id = b.seller_dealer_id LEFT JOIN dealers bd ON bd.id = b.buyer_dealer_id "
        "LEFT JOIN shops sh ON sh.id = b.buyer_shop_id LEFT JOIN customers cu ON cu.id = b.customer_id "
        "WHERE b.seller_dealer_id = :me OR b.buyer_dealer_id = :me ORDER BY b.id DESC LIMIT 200", {"me": d["id"]}).fetchall()
    return [dict(r) for r in rows]


def dealer_party(db, dealer_id):
    r = db.execute("SELECT name, level, code, mobile, gstin, address, district, mandal FROM dealers WHERE id = ?", (dealer_id,)).fetchone()
    return dict(r) if r else None


@router.get("/{bill_id}")
def bill_detail(bill_id: int, d=Depends(current_dealer), db=Depends(get_db)):
    b = db.execute("SELECT * FROM bills WHERE id = ?", (bill_id,)).fetchone()
    if not b or d["id"] not in (b["seller_dealer_id"], b["buyer_dealer_id"]):
        raise HTTPException(404, "Bill not found")
    if b["buyer_type"] == "DEALER":
        buyer = dealer_party(db, b["buyer_dealer_id"])
    elif b["buyer_type"] == "SHOP":
        s = db.execute("SELECT name, owner_name, mobile, address FROM shops WHERE id = ?", (b["buyer_shop_id"],)).fetchone()
        buyer = {**dict(s), "level": "SHOP", "code": None}
    else:
        c = db.execute("SELECT first_name, last_name, mobile FROM customers WHERE id = ?", (b["customer_id"],)).fetchone()
        buyer = {"name": f"{c['first_name']} {c['last_name'] or ''}".strip(), "mobile": c["mobile"], "level": "CUSTOMER", "code": None}
    reg = db.execute("SELECT vehicle_type, vehicle_number, warranty_start, warranty_end FROM battery_registrations WHERE bill_id = ?", (bill_id,)).fetchone()
    items = db.execute(
        "SELECT i.serial_no, p.model_name, p.battery_type, p.warranty_months, p.gst_percent, i.price, i.gst_amount, i.total, i.scheme_name "
        "FROM bill_items i JOIN batteries bt ON bt.serial_no = i.serial_no JOIN products p ON p.id = bt.product_id "
        "WHERE i.bill_id = ? ORDER BY i.id", (bill_id,)).fetchall()
    return {"id": b["id"], "bill_no": b["bill_no"], "bill_date": b["bill_date"], "subtotal": b["subtotal"],
            "gst_total": b["gst_total"], "total": b["total"], "seller": dealer_party(db, b["seller_dealer_id"]),
            "buyer": buyer, "items": [dict(i) for i in items], "registration": dict(reg) if reg else None}
