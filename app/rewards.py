"""Redeem points for rewards. HQ verifies, then releases (or rejects and the points are refunded)."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from .db import get_db
from .deps import current_dealer
from .programme import TIER_RANK, active_scheme, require_admin, tier_info

router = APIRouter(prefix="/api/rewards")


def balance(db, dealer_id):
    return db.execute("SELECT COALESCE(SUM(points), 0) FROM points_ledger WHERE dealer_id = ?", (dealer_id,)).fetchone()[0]


def eligibility(reward, tier_name, bal):
    need = reward["min_tier"] or "Member"
    if TIER_RANK.get(tier_name, 0) < TIER_RANK.get(need, 0):
        return False, f"Needs {need} tier"
    if bal < reward["points_required"]:
        return False, f"Needs {reward['points_required'] - bal} more points"
    return True, ""


@router.get("/me")
def my_rewards(d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] == "ADMIN":
        raise HTTPException(403, "Rewards apply to dealers only")
    info, bal = tier_info(db, d), balance(db, d["id"])
    rewards = []
    for r in db.execute("SELECT id, title, reward_type, points_required, min_tier FROM rewards WHERE active = 1 ORDER BY points_required"):
        ok, why = eligibility(r, info["tier"]["name"], bal)
        rewards.append({**dict(r), "eligible": ok, "reason": why})
    history = [dict(r) for r in db.execute(
        "SELECT r.id, r.status, r.points_used, r.requested_at, r.reviewed_at, r.admin_note, r.voucher_ref, w.title FROM redemptions r "
        "JOIN rewards w ON w.id = r.reward_id WHERE r.dealer_id = ? ORDER BY r.id DESC LIMIT 100", (d["id"],))]
    return {**info, "balance": bal, "scheme": active_scheme(db, d["level"]), "rewards": rewards, "redemptions": history}


class RedeemIn(BaseModel):
    reward_id: int


@router.post("/redeem")
def redeem(body: RedeemIn, d=Depends(current_dealer), db=Depends(get_db)):
    if d["level"] == "ADMIN":
        raise HTTPException(403, "Rewards apply to dealers only")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute("BEGIN IMMEDIATE")
    try:
        r = db.execute("SELECT * FROM rewards WHERE id = ? AND active = 1", (body.reward_id,)).fetchone()
        if not r:
            raise HTTPException(404, "This reward is not available")
        ok, why = eligibility(r, tier_info(db, d)["tier"]["name"], balance(db, d["id"]))   # checked again inside the transaction
        if not ok:
            raise HTTPException(400, why)
        rid = db.execute("INSERT INTO redemptions (dealer_id, reward_id, points_used, requested_at) VALUES (?,?,?,?)", (d["id"], r["id"], r["points_required"], stamp)).lastrowid
        db.execute("INSERT INTO points_ledger (dealer_id, serial_no, event, points, note, created_at) VALUES (?,NULL,'REDEEM',?,?,?)",
                   (d["id"], -r["points_required"], f"Redemption #{rid}: {r['title']}", stamp))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"id": rid, "message": "Request sent. Exide HQ will verify and release it"}


@router.get("/admin/redemptions")
def admin_list(status: str = "", d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    sql = ("SELECT r.id, r.status, r.points_used, r.requested_at, r.reviewed_at, r.admin_note, r.voucher_ref, w.title, w.reward_type, "
           "dl.name AS dealer_name, dl.code AS dealer_code, dl.level AS dealer_level, dl.mobile AS dealer_mobile FROM redemptions r "
           "JOIN rewards w ON w.id = r.reward_id JOIN dealers dl ON dl.id = r.dealer_id")
    rows = db.execute(sql + (" WHERE r.status = ?" if status else "") + " ORDER BY r.id DESC LIMIT 200", (status,) if status else ()).fetchall()
    return [dict(r) for r in rows]


class ReviewIn(BaseModel):
    action: str            # approve | reject | release
    note: str = ""
    voucher_ref: str = ""


NEXT = {"REQUESTED": {"approve": "APPROVED", "reject": "REJECTED"}, "APPROVED": {"release": "RELEASED", "reject": "REJECTED"}}


@router.post("/admin/redemptions/{rid}")
def review(rid: int, body: ReviewIn, d=Depends(current_dealer), db=Depends(get_db)):
    require_admin(d)
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    db.execute("BEGIN IMMEDIATE")
    try:
        r = db.execute("SELECT * FROM redemptions WHERE id = ?", (rid,)).fetchone()
        if not r:
            raise HTTPException(404, "Redemption not found")
        new = NEXT.get(r["status"], {}).get(body.action)
        if not new:
            raise HTTPException(400, f"A {r['status'].lower()} redemption cannot be {body.action}d")
        if body.action == "reject":
            if not body.note.strip():
                raise HTTPException(400, "Write the reason for rejecting")
            db.execute("INSERT INTO points_ledger (dealer_id, serial_no, event, points, note, created_at) VALUES (?,NULL,'ADJUST',?,?,?)",
                       (r["dealer_id"], r["points_used"], f"Refund: redemption #{rid} rejected", stamp))
        db.execute("UPDATE redemptions SET status = ?, reviewed_at = ?, admin_note = COALESCE(NULLIF(?, ''), admin_note), voucher_ref = COALESCE(NULLIF(?, ''), voucher_ref) WHERE id = ?",
                   (new, stamp, body.note.strip(), body.voucher_ref.strip(), rid))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"status": new}
