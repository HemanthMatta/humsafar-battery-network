# Humsafar Battery Network

Battery distribution and rewards platform for Andhra Pradesh. Tracks every battery by serial number from factory to State dealer, Mandal dealer, Sub dealer/shop and finally the customer, with tiered points and OTP-verified warranty registration.

> Demo project for learning purposes, not affiliated with Exide Industries.

## Roles
| Role | Code | Login | Sees |
|---|---|---|---|
| Admin (HQ) | EXIDE-HQ | mobile + passkey | State dealers |
| State dealer | ST-AP-01 | mobile + passkey | Mandal dealers only |
| Mandal dealer | 5 digits starting with 4 (43106) | mobile + passkey | Own sub dealers + shops |
| Sub dealer | 6-digit Humsafar code starting with 9 | mobile + passkey | Own shops; own code + mandal code |
| Normal shop | none | no login | bills tracked under the parent dealer |
| Customer | none | mobile + passkey | Own batteries, warranty, seller codes |

## Features
**Phase 1**
- Full SQL schema (21 tables) with seed data
- FastAPI JWT login with mobile number + passkey, lockout after 5 wrong attempts
- Role-based network view and dealer codes

**Phase 2**
- Factory stock: Exide HQ adds serial-numbered batteries (paste a list or generate a range)
- Billing with GST and auto bill numbers (`MD43106-2026-0001`); stock check, connection rules and serial ownership enforced in one transaction
- Serial tracking from factory to the last dealer or shop (sub dealers never see state-level identities)
- Bill history and printable tax invoice

**Phase 3**
- Dealers are added by their parent (HQ adds state, state adds mandal, mandal adds sub dealers and shops) and activate themselves on first login with OTP, shop details, map location and passkey
- Shop location pinned on an OpenStreetMap map (latitude and longitude saved)
- Customer self-registration (name, mobile, area, pincode, OTP, passkey), customer login, and a page with their batteries, warranty and seller codes
- Forgot passkey (OTP, new passkey + confirm) for registered dealers and customers only
- Customer battery registration by mandal/sub dealers with customer OTP, warranty dates and a customer bill
- Points ledger: purchase points and registration points by battery type

**Phase 4**
- Dealer tiers by batteries sold in the financial year (1 April to 31 March): Member, Silver, Gold, Platinum, each with bonus points on every purchase and registration
- Schemes such as 15+1 applied automatically on the purchase bill (the free batteries carry zero price and still earn points)
- Rewards (gift vouchers, cash) with a minimum tier; dealers redeem from the app, points are held at once, Exide HQ verifies and releases, or rejects and the points are refunded
- Admin screens for redemptions and for tiers, schemes, rewards and points rules

## Run (Windows)
```bash
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
python database/seed.py
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000. Demo passkey for the active accounts: `Exide@123`

| Account | Code | Mobile | Status |
|---|---|---|---|
| Admin (HQ) | EXIDE-HQ | 9000000001 | active |
| State dealer | ST-AP-01 | 9000000002 | active |
| Mandal dealer | 43106 | 9848637215 | activate first |
| Sub dealers | 927341, 963508, 984126, 915872 | 9966224081, 9849807356, 9948069142, 9533331678 | activate first |

The mandal and sub dealer mobile numbers are placeholders. To test with real people, add dealers with their own numbers from the dashboard. OTP is a mock in this demo and is shown on screen instead of being sent by SMS.

## Try it
1. Activate the mandal dealer (*First time? Activate dealer account*): OTP, shop details, map pin, passkey.
2. Log in as Admin and bill batteries to the State dealer, then State to Mandal, then Mandal to a sub dealer.
3. Activate a sub dealer, log in, open **Register battery** and register one to a customer.
4. Register as a customer with the same mobile number and see the battery, warranty and seller codes.
5. Open **Track serial**, **Points** and **Rewards**; as Admin, approve and release a redemption under **Redemptions**.

## Roadmap
- Phase 5: customer lookup by serial number, fitments and nearby dealer prices, real SMS

**Stack:** Python, FastAPI, SQLite (PostgreSQL-ready), HTML/CSS/JS, Leaflet + OpenStreetMap
