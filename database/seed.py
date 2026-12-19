"""Creates humsafar.db from schema.sql and loads demo data. Demo passkey for everyone: Exide@123"""
import sqlite3, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.security import hash_password

HERE = Path(__file__).resolve().parent
DB = HERE / "humsafar.db"
DB.unlink(missing_ok=True)
con = sqlite3.connect(DB)
con.executescript((HERE / "schema.sql").read_text())

dealers = [  # id, name, level, code, parent, mobile, district, mandal
    (1, "Exide Head Office", "ADMIN", "EXIDE-HQ", None, "9000000001", None, None),
    (2, "Telangana State Distributors", "STATE", "ST-TS-01", 1, "9000000002", "Hyderabad", None),
    (3, "Sri Sai Batteries", "MANDAL", "34567", 2, "9000000003", "Ranga Reddy", "Shamshabad"),
    (4, "Lakshmi Power House", "MANDAL", "45678", 2, "9000000004", "Medchal", "Keesara"),
    (5, "Ravi Auto Spares", "SUB", "123456", 3, "9848000001", "Ranga Reddy", "Shamshabad"),
    (6, "Venkat Battery Point", "SUB", "123457", 3, "9848000002", "Ranga Reddy", "Shamshabad"),
    (7, "Srinivas Motors", "SUB", "123458", 3, "9848000003", "Ranga Reddy", "Rajendranagar"),
    (8, "Mahesh Batteries", "SUB", "234567", 3, "9848000004", "Ranga Reddy", "Chevella"),
    (9, "Anand Power Solutions", "SUB", "876900", 3, "9848000005", "Ranga Reddy", "Moinabad"),
    (10, "Kiran Auto Care", "SUB", "345678", 4, "9848000006", "Medchal", "Keesara"),
]
con.executemany("INSERT INTO dealers (id,name,level,code,parent_id,mobile,district,mandal) VALUES (?,?,?,?,?,?,?,?)", dealers)
pw = hash_password("Exide@123")
con.executemany("INSERT INTO users (dealer_id, password_hash) VALUES (?,?)", [(d[0], pw) for d in dealers])
con.executemany("INSERT INTO shops (name, owner_name, mobile, parent_dealer_id) VALUES (?,?,?,?)", [
    ("Balaji Cycle Works", "Balaji", "9700000001", 5),
    ("Durga Garage", "Durga Prasad", "9700000002", 5),
    ("Om Sai Electricals", "Naresh", "9700000003", 3),
])
con.executemany("INSERT INTO products (model_name,battery_type,capacity_ah,mrp,warranty_months) VALUES (?,?,?,?,?)", [
    ("Xplore XLTZ4", "BIKE", 3, 1450, 24),
    ("Matrix MTRED40LBH", "CAR", 40, 5200, 36),
    ("InvaMaster IMTT1500", "INVERTER", 150, 14500, 48),
])
con.execute("INSERT INTO factories (name, location) VALUES ('Factory Unit 1', 'Demo plant')")
for prefix, pid, n in [("EXB", 1, 30), ("EXC", 2, 30), ("EXI", 3, 15)]:   # serials printed at the factory
    con.executemany("INSERT INTO batteries (serial_no, product_id, factory_id, manufactured_on) VALUES (?,?,1,'2026-12-01')",
                    [(f"{prefix}{i:06d}", pid) for i in range(1, n + 1)])
con.executemany("INSERT INTO points_rules (dealer_level,event,battery_type,points_per_unit) VALUES (?,?,?,?)", [
    ("STATE","PURCHASE","BIKE",1), ("STATE","PURCHASE","CAR",3), ("STATE","PURCHASE","INVERTER",5),
    ("MANDAL","PURCHASE","BIKE",2), ("MANDAL","PURCHASE","CAR",5), ("MANDAL","PURCHASE","INVERTER",8),
    ("MANDAL","REGISTRATION","BIKE",3), ("MANDAL","REGISTRATION","CAR",8), ("MANDAL","REGISTRATION","INVERTER",12),
    ("SUB","PURCHASE","BIKE",2), ("SUB","PURCHASE","CAR",4), ("SUB","PURCHASE","INVERTER",6),
    ("SUB","REGISTRATION","BIKE",4), ("SUB","REGISTRATION","CAR",10), ("SUB","REGISTRATION","INVERTER",15),
])
con.executemany("INSERT INTO tiers (dealer_level,name,min_yearly_sales,benefits) VALUES (?,?,?,?)", [
    ("MANDAL","Silver",100,"Base rewards"), ("MANDAL","Gold",300,"Extra 5% points + trip voucher"),
    ("MANDAL","Platinum",600,"Extra 10% points + cash bonus"),
    ("SUB","Silver",100,"Base rewards"), ("SUB","Gold",250,"Extra 5% points"), ("SUB","Platinum",500,"Extra 10% points + cash bonus"),
])
con.execute("INSERT INTO schemes (dealer_level,name,buy_qty,free_qty) VALUES ('MANDAL','15+1 Offer',15,1)")
con.executemany("INSERT INTO rewards (title,reward_type,points_required,min_tier) VALUES (?,?,?,?)", [
    ("Amazon Gift Voucher Rs.1000", "VOUCHER", 500, "Silver"), ("Cash Rs.5000", "CASH", 2500, "Gold"),
])
con.commit()
print("Database ready:", DB)
