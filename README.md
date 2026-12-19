# Humsafar Battery Network

Battery distribution and rewards platform. Tracks every battery by serial number from factory to State dealer, Mandal dealer, Sub dealer/shop and finally the customer, with tiered points and OTP-verified warranty registration.

> Demo project for learning purposes, not affiliated with Exide Industries.

## Roles
| Role | Code | Sees |
|---|---|---|
| Admin (HQ) | EXIDE-HQ | State dealers |
| State dealer | ST-TS-01 | Mandal dealers only |
| Mandal dealer | 5 digits (34567) | Own sub dealers + shops |
| Sub dealer | 6-digit Humsafar code | Own shops; sees own + mandal code |
| Normal shop | none | No login; bills tracked under parent dealer |
| Customer | none | Mobile + OTP (Phase 3) |

## Features
**Phase 1**
- Full SQL schema (21 tables) with seed data
- FastAPI JWT login with mobile number + passkey, lockout after 5 wrong attempts
- Role-based network view and dealer codes

**Phase 2**
- Factory stock: Exide HQ adds serial-numbered batteries (paste a list or generate a range)
- Billing with GST and auto bill numbers (`MD34567-2026-0001`); stock check, connection rules and serial ownership enforced in one transaction
- Serial tracking: full journey from factory to the last dealer or shop (sub dealers never see state-level identities)
- Bill history and printable tax invoice

## Run (Windows)
```bash
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python database/seed.py
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000 and log in with a mobile number. Demo passkey for all accounts: `Exide@123`

| Role | Mobile |
|---|---|
| Admin (HQ) | 9000000001 |
| State dealer | 9000000002 |
| Mandal dealer (34567) | 9000000003 |
| Sub dealer (123456) | 9848000001 |

## Try it
1. Log in as Admin, create a bill sending 10 batteries to the State dealer.
2. Log in as State dealer, bill 6 of them to the Mandal dealer.
3. Log in as Mandal dealer, bill 3 to a sub dealer.
4. Open **Track serial** with any serial number to see its full journey.

## Roadmap
- Phase 3: customer registration with OTP, warranty, points ledger
- Phase 4: tiers, 15+1 schemes, rewards and redemption approval
- Phase 5: customer portal (fitments, warranty lookup)

**Stack:** Python, FastAPI, SQLite (PostgreSQL-ready), HTML/CSS/JS