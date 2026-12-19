# Humsafar Battery Network

Battery distribution and rewards platform. Tracks every battery by serial number from factory to State dealer, Mandal dealer, Sub dealer/shop and finally the customer, with tiered points and OTP-verified warranty registration. 
"Demo project for learning purposes, not affiliated with Exide Industries."

## Roles
| Role | Code | Sees |
|---|---|---|
| Admin (HQ) | EXIDE-HQ | State dealers |
| State dealer | ST-TS-01 | Mandal dealers only |
| Mandal dealer | 5 digits (34567) | Own sub dealers + shops |
| Sub dealer | 6-digit Humsafar code | Own shops; sees own + mandal code |
| Normal shop | none | No login; bills tracked under parent dealer |
| Customer | none | Mobile + OTP (Phase 3) |

## Phase 1 (this release)
Full SQL schema (21 tables), seed data, FastAPI JWT login by code or mobile, role-based network view, lockout after 5 wrong passkeys.

## Phase 2
- Factory stock: Exide HQ adds serial-numbered batteries (paste list or generate a range)
- Billing with GST and auto bill numbers (`MD34567-2026-0001`); stock check, connection rules and serial ownership enforced in one transaction
- Serial tracking: full journey from factory to the last dealer or shop (sub dealers never see state-level identities)
- Bill history and printable tax invoice

## Run
```bash
pip install -r requirements.txt
python database/seed.py
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000. Demo passkey for all accounts: `Exide@123`
Try: `123456` (sub dealer), `34567` (mandal), `ST-TS-01` (state), `EXIDE-HQ` (admin).

## Roadmap
3. Customer registration, OTP, points ledger
4. Tiers, 15+1 schemes, rewards and redemption approval
5. Customer portal (fitments, warranty lookup)

Stack: Python, FastAPI, SQLite (PostgreSQL-ready), HTML/CSS/JS.

Demo project for learning purposes, not affiliated with Exide Industries.
