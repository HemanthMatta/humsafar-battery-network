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

STATE = "Andhra Pradesh"
dealers = [  # id, name, level, code, parent, mobile
    (1, "Exide Head Office", "ADMIN", "EXIDE-HQ", None, "9000000001"),
    (2, "Andhra Pradesh State Distributors", "STATE", "ST-AP-01", 1, "9000000002"),
    (3, "Sri Venkateswara Batteries Sales and Services", "MANDAL", "43106", 2, "9848637215"),
    (4, "Sri Prakash Battery Works", "SUB", "927341", 3, "9966224081"),
    (5, "Sri Sai Batteries", "SUB", "963508", 3, "9849807356"),
    (6, "Krishna Batteries", "SUB", "984126", 3, "9948069142"),
    (7, "Kalyan Battery Works", "SUB", "915872", 3, "9533331678"),
]   # placeholder mobiles: replace with real numbers from the app (Add dealer) when testing with real people
con.executemany("INSERT INTO dealers (id,name,level,code,parent_id,mobile,state) VALUES (?,?,?,?,?,?,?)", [d + (STATE,) for d in dealers])
pw = hash_password("Exide@123")
# Admin and State dealer can log in right away. Mandal and sub dealers start un-activated: they activate with an OTP on first login.
con.executemany("INSERT INTO users (dealer_id, password_hash) VALUES (?,?)", [(d[0], pw if d[0] <= 2 else None) for d in dealers])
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
