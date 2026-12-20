"""Mock OTP service. In mock mode the OTP is returned to the screen instead of an SMS.
To go live: send `otp` by SMS in `issue()` (MSG91/Twilio) and set HUMSAFAR_MOCK_OTP=0."""
import hashlib, hmac, os, secrets, time
from fastapi import HTTPException
from .security import SECRET

MOCK = os.getenv("HUMSAFAR_MOCK_OTP", "1") == "1"
TTL, MAX_ATTEMPTS, RESEND_GAP = 300, 5, 30


def _hash(mobile, purpose, otp):
    return hashlib.sha256(f"{mobile}|{purpose}|{otp}|{SECRET}".encode()).hexdigest()


def issue(db, mobile, purpose):
    now = int(time.time())
    last = db.execute("SELECT created_at FROM otp_logs WHERE mobile = ? AND purpose = ? ORDER BY id DESC LIMIT 1", (mobile, purpose)).fetchone()
    if last and now - last["created_at"] < RESEND_GAP:
        raise HTTPException(429, f"Please wait {RESEND_GAP - (now - last['created_at'])} seconds before asking for a new OTP")
    otp = f"{secrets.randbelow(10**6):06d}"
    db.execute("INSERT INTO otp_logs (mobile, purpose, otp_hash, expires_at, created_at) VALUES (?,?,?,?,?)",
               (mobile, purpose, _hash(mobile, purpose, otp), now + TTL, now))
    db.commit()
    return {"message": f"OTP sent to XXXXXX{mobile[-4:]}", "dev_otp": otp if MOCK else None}


def check(db, mobile, purpose, otp):
    row = db.execute("SELECT * FROM otp_logs WHERE mobile = ? AND purpose = ? AND verified = 0 ORDER BY id DESC LIMIT 1", (mobile, purpose)).fetchone()
    if not row:
        raise HTTPException(400, "Request an OTP first")
    if row["expires_at"] < time.time():
        raise HTTPException(400, "OTP expired. Request a new one")
    if row["attempts"] >= MAX_ATTEMPTS:
        raise HTTPException(429, "Too many wrong attempts. Request a new OTP")
    if not hmac.compare_digest(row["otp_hash"], _hash(mobile, purpose, (otp or "").strip())):
        db.execute("UPDATE otp_logs SET attempts = attempts + 1 WHERE id = ?", (row["id"],))
        db.commit()
        raise HTTPException(400, "Wrong OTP")
    db.execute("UPDATE otp_logs SET verified = 1 WHERE id = ?", (row["id"],))
    db.commit()
