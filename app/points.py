from fastapi import APIRouter, Depends, HTTPException
from .db import get_db
from .deps import current_dealer

router = APIRouter(prefix="/api/points")


def rule_map(db):
    """{(dealer_level, event, battery_type): points_per_unit}"""
    return {(r["dealer_level"], r["event"], r["battery_type"]): r["points_per_unit"] for r in db.execute("SELECT * FROM points_rules")}


@router.get("")
def my_points(d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] == "ADMIN":
        raise HTTPException(403, "Points apply to dealers only")
    by_event = [dict(r) for r in db.execute(
        "SELECT event, COUNT(*) AS entries, SUM(points) AS points FROM points_ledger WHERE dealer_id = ? GROUP BY event", (d["id"],))]
    ledger = [dict(r) for r in db.execute(
        "SELECT l.created_at, l.event, l.points, l.serial_no, l.note, p.model_name, p.battery_type FROM points_ledger l "
        "LEFT JOIN batteries b ON b.serial_no = l.serial_no LEFT JOIN products p ON p.id = b.product_id "
        "WHERE l.dealer_id = ? ORDER BY l.id DESC LIMIT 200", (d["id"],))]
    return {"balance": sum(e["points"] for e in by_event), "by_event": by_event, "ledger": ledger}
