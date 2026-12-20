-- Humsafar Battery Distribution Network: full schema (SQLite; PostgreSQL-friendly)
PRAGMA foreign_keys = ON;

-- ---------- Network ----------
CREATE TABLE dealers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  level TEXT NOT NULL CHECK (level IN ('ADMIN','STATE','MANDAL','SUB')),
  code TEXT NOT NULL UNIQUE,            -- STATE: ST-xx | MANDAL: 5 digits | SUB: 6-digit Humsafar code
  parent_id INTEGER REFERENCES dealers(id),
  mobile TEXT NOT NULL UNIQUE,
  gstin TEXT, state TEXT, district TEXT, mandal TEXT, address TEXT,
  owner_name TEXT, pincode TEXT, latitude REAL, longitude REAL,   -- filled by the dealer at first-time activation
  status TEXT NOT NULL DEFAULT 'ACTIVE',
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CHECK ((level = 'MANDAL' AND length(code) = 5 AND code LIKE '4%')      -- mandal codes: 5 digits starting with 4
     OR (level = 'SUB' AND length(code) = 6 AND code LIKE '9%')         -- Humsafar codes: 6 digits starting with 9
     OR level IN ('ADMIN','STATE'))
);

CREATE TABLE users (                     -- login accounts for dealers (shops have NO login)
  id INTEGER PRIMARY KEY,
  dealer_id INTEGER NOT NULL UNIQUE REFERENCES dealers(id),
  password_hash TEXT,                    -- NULL until the dealer activates the account with an OTP
  failed_attempts INTEGER NOT NULL DEFAULT 0,
  locked_until INTEGER NOT NULL DEFAULT 0,
  last_login TEXT
);

CREATE TABLE shops (                     -- normal shops: no login, no code, no points
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL, owner_name TEXT, mobile TEXT, address TEXT,
  parent_dealer_id INTEGER NOT NULL REFERENCES dealers(id)   -- MANDAL or SUB dealer
);

CREATE TABLE customers (                 -- login by mobile + OTP
  id INTEGER PRIMARY KEY,
  first_name TEXT NOT NULL, last_name TEXT, mobile TEXT NOT NULL UNIQUE,
  area TEXT, pincode TEXT, password_hash TEXT,       -- password_hash NULL until the customer registers/activates
  failed_attempts INTEGER NOT NULL DEFAULT 0, locked_until INTEGER NOT NULL DEFAULT 0
);

-- ---------- Products & serial tracking ----------
CREATE TABLE products (
  id INTEGER PRIMARY KEY,
  model_name TEXT NOT NULL UNIQUE,
  battery_type TEXT NOT NULL CHECK (battery_type IN ('BIKE','CAR','INVERTER','COMMERCIAL')),
  capacity_ah INTEGER, mrp REAL NOT NULL, gst_percent REAL NOT NULL DEFAULT 18,
  warranty_months INTEGER NOT NULL
);

CREATE TABLE factories (id INTEGER PRIMARY KEY, name TEXT NOT NULL, location TEXT);

CREATE TABLE batteries (
  serial_no TEXT PRIMARY KEY,
  product_id INTEGER NOT NULL REFERENCES products(id),
  factory_id INTEGER NOT NULL REFERENCES factories(id),
  manufactured_on TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'IN_FACTORY'
    CHECK (status IN ('IN_FACTORY','WITH_STATE','WITH_MANDAL','WITH_SUB','WITH_SHOP','SOLD','REGISTERED')),
  holder_dealer_id INTEGER REFERENCES dealers(id),
  holder_shop_id INTEGER REFERENCES shops(id)
);

CREATE TABLE bills (
  id INTEGER PRIMARY KEY,
  bill_no TEXT NOT NULL UNIQUE,
  seller_dealer_id INTEGER REFERENCES dealers(id),       -- NULL = factory
  buyer_type TEXT NOT NULL CHECK (buyer_type IN ('DEALER','SHOP','CUSTOMER')),
  buyer_dealer_id INTEGER REFERENCES dealers(id),
  buyer_shop_id INTEGER REFERENCES shops(id),
  customer_id INTEGER REFERENCES customers(id),
  bill_date TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  subtotal REAL NOT NULL, gst_total REAL NOT NULL, total REAL NOT NULL
);

CREATE TABLE bill_items (
  id INTEGER PRIMARY KEY,
  bill_id INTEGER NOT NULL REFERENCES bills(id),
  serial_no TEXT NOT NULL REFERENCES batteries(serial_no),
  price REAL NOT NULL, gst_amount REAL NOT NULL, total REAL NOT NULL,
  scheme_name TEXT                        -- set when the battery is free under a scheme such as 15+1
);

CREATE TABLE battery_movements (         -- full journey: factory -> state -> mandal -> sub/shop -> customer
  id INTEGER PRIMARY KEY,
  serial_no TEXT NOT NULL REFERENCES batteries(serial_no),
  from_dealer_id INTEGER REFERENCES dealers(id),
  to_dealer_id INTEGER REFERENCES dealers(id),
  to_shop_id INTEGER REFERENCES shops(id),
  bill_id INTEGER REFERENCES bills(id),
  moved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- ---------- Customer registration (OTP verified, India-wide) ----------
CREATE TABLE battery_registrations (
  id INTEGER PRIMARY KEY,
  serial_no TEXT NOT NULL UNIQUE REFERENCES batteries(serial_no),
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  registered_by_dealer_id INTEGER NOT NULL REFERENCES dealers(id),  -- mandal or sub dealer only
  via_shop_id INTEGER REFERENCES shops(id),
  vehicle_type TEXT CHECK (vehicle_type IN ('BIKE','CAR','BUS','LORRY','OTHER')),  -- NULL for inverter
  vehicle_number TEXT,
  warranty_start TEXT NOT NULL, warranty_end TEXT NOT NULL,
  otp_verified_at TEXT NOT NULL,
  bill_id INTEGER REFERENCES bills(id)
);

CREATE TABLE otp_logs (
  id INTEGER PRIMARY KEY,
  mobile TEXT NOT NULL, purpose TEXT NOT NULL,   -- REGISTRATION | CUSTOMER_LOGIN | LOOKUP
  otp_hash TEXT NOT NULL, expires_at INTEGER NOT NULL,
  attempts INTEGER NOT NULL DEFAULT 0, verified INTEGER NOT NULL DEFAULT 0,
  created_at INTEGER NOT NULL DEFAULT 0
);

-- ---------- Points, tiers, schemes, rewards ----------
CREATE TABLE points_rules (
  id INTEGER PRIMARY KEY,
  dealer_level TEXT NOT NULL CHECK (dealer_level IN ('STATE','MANDAL','SUB')),
  event TEXT NOT NULL CHECK (event IN ('PURCHASE','REGISTRATION')),
  battery_type TEXT NOT NULL,
  points_per_unit INTEGER NOT NULL,
  UNIQUE (dealer_level, event, battery_type)
);

CREATE TABLE points_ledger (
  id INTEGER PRIMARY KEY,
  dealer_id INTEGER NOT NULL REFERENCES dealers(id),
  serial_no TEXT REFERENCES batteries(serial_no),
  event TEXT NOT NULL CHECK (event IN ('PURCHASE','REGISTRATION','REDEEM','ADJUST','BONUS')),
  points INTEGER NOT NULL,               -- negative for redemption
  note TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE tiers (
  id INTEGER PRIMARY KEY,
  dealer_level TEXT NOT NULL, name TEXT NOT NULL,
  min_yearly_sales INTEGER NOT NULL, benefits TEXT,
  bonus_percent REAL NOT NULL DEFAULT 0,   -- extra points on every purchase/registration while in this tier
  UNIQUE (dealer_level, name)
);

CREATE TABLE schemes (                    -- e.g. 15+1 offers
  id INTEGER PRIMARY KEY,
  dealer_level TEXT NOT NULL, name TEXT NOT NULL,
  buy_qty INTEGER NOT NULL, free_qty INTEGER NOT NULL,
  valid_from TEXT, valid_to TEXT, active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE rewards (
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL, reward_type TEXT NOT NULL CHECK (reward_type IN ('VOUCHER','CASH')),
  points_required INTEGER NOT NULL, min_tier TEXT, active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE redemptions (
  id INTEGER PRIMARY KEY,
  dealer_id INTEGER NOT NULL REFERENCES dealers(id),
  reward_id INTEGER NOT NULL REFERENCES rewards(id),
  points_used INTEGER NOT NULL,
  status TEXT NOT NULL DEFAULT 'REQUESTED' CHECK (status IN ('REQUESTED','APPROVED','REJECTED','RELEASED')),
  requested_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, reviewed_at TEXT,
  admin_note TEXT, voucher_ref TEXT
);

-- ---------- Fitments ----------
CREATE TABLE vehicle_models (
  id INTEGER PRIMARY KEY, vehicle_type TEXT NOT NULL, make TEXT NOT NULL, model TEXT NOT NULL,
  UNIQUE (vehicle_type, make, model)
);
CREATE TABLE fitments (
  vehicle_model_id INTEGER NOT NULL REFERENCES vehicle_models(id),
  product_id INTEGER NOT NULL REFERENCES products(id),
  PRIMARY KEY (vehicle_model_id, product_id)
);

CREATE INDEX idx_dealers_parent ON dealers(parent_id);
CREATE INDEX idx_shops_parent ON shops(parent_dealer_id);
CREATE INDEX idx_movements_serial ON battery_movements(serial_no);
CREATE INDEX idx_ledger_dealer ON points_ledger(dealer_id);
CREATE INDEX idx_reg_customer ON battery_registrations(customer_id);
CREATE INDEX idx_batteries_holder ON batteries(holder_dealer_id, status);
CREATE UNIQUE INDEX uq_points_once ON points_ledger(dealer_id, serial_no, event) WHERE event IN ('PURCHASE','REGISTRATION');
