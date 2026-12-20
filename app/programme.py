"""Financial-year tiers, 15+1 style schemes and the admin programme set-up."""
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .db import get_db
from .deps import current_dealer

router = APIRouter(prefix="/api/programme")
TIER_RANK = {"Member": 0, "Silver": 1, "Gold": 2, "Platinum": 3}


def fy_bounds(today=None):
    """Indian financial year: 1 April to 31 March. Returns (start, next_start, label)."""
    t = today or date.today()
    y = t.year if t.month >= 4 else t.year - 1
    return f"{y}-04-01", f"{y + 1}-04-01", f"{y}-{str(y + 1)[-2:]}"


def sales_count(db, dealer_id, start, end):
    """Batteries this dealer sold (to dealers, shops and customers) in the financial year."""
    return db.execute("SELECT COUNT(*) FROM bill_items i JOIN bills b ON b.id = i.bill_id WHERE b.seller_dealer_id = ? AND b.bill_date >= ? AND b.bill_date < ?",
                      (dealer_id, start, end)).fetchone()[0]


def tier_info(db, dealer):
    start, end, label = fy_bounds()
    sales = sales_count(db, dealer["id"], start, end)
    cur, nxt = {"name": "Member", "min_yearly_sales": 0, "bonus_percent": 0, "benefits": ""}, None
    for t in db.execute("SELECT name, min_yearly_sales, bonus_percent, benefits FROM tiers WHERE dealer_level = ? ORDER BY min_yearly_sales", (dealer["level"],)):
        if sales >= t["min_yearly_sales"]:
            cur = dict(t)
        elif nxt is None:
            nxt = {"name": t["name"], "min_yearly_sales": t["min_yearly_sales"], "needed": t["min_yearly_sales"] - sales, "bonus_percent": t["bonus_percent"]}
    return {"fy": label, "sales": sales, "tier": cur, "next": nxt}


def credit_bonus(db, dealer_id, level, base_points, stamp):
    """Adds the tier bonus on top of points just earned. Call inside the same transaction."""
    if base_points <= 0:
        return 0
    t = tier_info(db, {"id": dealer_id, "level": level})["tier"]
    bonus = int(base_points * t["bonus_percent"] / 100 + 0.5)
    if bonus > 0:
        db.execute("INSERT INTO points_ledger (dealer_id, serial_no, event, points, note, created_at) VALUES (?,NULL,'BONUS',?,?,?)",
                   (dealer_id, bonus, f"{t['name']} tier bonus {t['bonus_percent']:g}% on {base_points} points", stamp))
    return bonus


def active_scheme(db, level):
    today = date.today().isoformat()
    r = db.execute("SELECT id, name, buy_qty, free_qty FROM schemes WHERE dealer_level = ? AND active = 1 AND (valid_from IS NULL OR valid_from <= ?) "
                   "AND (valid_to IS NULL OR valid_to >= ?) ORDER BY CAST(free_qty AS REAL) / (buy_qty + free_qty) DESC LIMIT 1", (level, today, today)).fetchone()
    return dict(r) if r else None


def require_admin(d):
    if d["level"] != "ADMIN":
        raise HTTPException(403, "Only Exide HQ can do this")


@router.get("/me")
def my_programme(d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] == "ADMIN":
        raise HTTPException(403, "Tiers apply to dealers only")
    return {**tier_info(db, d), "scheme": active_scheme(db, d["level"])}


@router.get("/admin")
def admin_view(d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    q = lambda sql: [dict(r) for r in db.execute(sql)]
    return {"tiers": q("SELECT * FROM tiers ORDER BY dealer_level, min_yearly_sales"), "schemes": q("SELECT * FROM schemes ORDER BY dealer_level, id"),
            "rewards": q("SELECT * FROM rewards ORDER BY points_required"), "rules": q("SELECT * FROM points_rules ORDER BY dealer_level, event, battery_type")}


class SchemeIn(BaseModel):
    dealer_level: str
    name: str
    buy_qty: int
    free_qty: int


@router.post("/admin/schemes")
def add_scheme(body: SchemeIn, d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    if body.dealer_level not in ("STATE", "MANDAL", "SUB"):
        raise HTTPException(400, "Choose the dealer level")
    if not 2 <= len(body.name.strip()) <= 40 or not 1 <= body.buy_qty <= 1000 or not 1 <= body.free_qty <= 100:
        raise HTTPException(400, "Enter a scheme name, buy quantity (1-1000) and free quantity (1-100)")
    db.execute("INSERT INTO schemes (dealer_level, name, buy_qty, free_qty) VALUES (?,?,?,?)", (body.dealer_level, body.name.strip(), body.buy_qty, body.free_qty))
    db.commit()
    return {"message": "Scheme added"}


class RewardIn(BaseModel):
    title: str
    reward_type: str
    points_required: int
    min_tier: str = "Member"


@router.post("/admin/rewards")
def add_reward(body: RewardIn, d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    if not 3 <= len(body.title.strip()) <= 60 or body.reward_type not in ("VOUCHER", "CASH") or not 1 <= body.points_required <= 1_000_000 or body.min_tier not in TIER_RANK:
        raise HTTPException(400, "Enter the reward title, type, points and minimum tier")
    db.execute("INSERT INTO rewards (title, reward_type, points_required, min_tier) VALUES (?,?,?,?)", (body.title.strip(), body.reward_type, body.points_required, body.min_tier))
    db.commit()
    return {"message": "Reward added"}


@router.post("/admin/{kind}/{item_id}/toggle")
def toggle(kind: str, item_id: int, d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    if kind not in ("schemes", "rewards"):
        raise HTTPException(404, "Not found")
    cur = db.execute(f"UPDATE {kind} SET active = 1 - active WHERE id = ?", (item_id,))
    if not cur.rowcount:
        raise HTTPException(404, "Not found")
    db.commit()
    return {"message": "Updated"}
