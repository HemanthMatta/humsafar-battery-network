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
    ("STATE","PURCHASE","BIKE",5), ("STATE","PURCHASE","CAR",15), ("STATE","PURCHASE","INVERTER",25),
    ("MANDAL","PURCHASE","BIKE",10), ("MANDAL","PURCHASE","CAR",25), ("MANDAL","PURCHASE","INVERTER",40),
    ("MANDAL","REGISTRATION","BIKE",15), ("MANDAL","REGISTRATION","CAR",40), ("MANDAL","REGISTRATION","INVERTER",60),
    ("SUB","PURCHASE","BIKE",10), ("SUB","PURCHASE","CAR",20), ("SUB","PURCHASE","INVERTER",30),
    ("SUB","REGISTRATION","BIKE",20), ("SUB","REGISTRATION","CAR",50), ("SUB","REGISTRATION","INVERTER",75),
])
# Tiers by batteries sold in the financial year (1 April to 31 March). Bonus % is added on every points credit while in the tier.
con.executemany("INSERT INTO tiers (dealer_level,name,min_yearly_sales,bonus_percent,benefits) VALUES (?,?,?,?,?)", [
    ("STATE","Member",0,0,"Base points"), ("STATE","Silver",500,2,"2% bonus points"), ("STATE","Gold",1500,5,"5% bonus points, gift vouchers"), ("STATE","Platinum",3000,10,"10% bonus points, cash rewards"),
    ("MANDAL","Member",0,0,"Base points"), ("MANDAL","Silver",100,2,"2% bonus points"), ("MANDAL","Gold",300,5,"5% bonus points, cash rewards"), ("MANDAL","Platinum",600,10,"10% bonus points, top cash rewards"),
    ("SUB","Member",0,0,"Base points"), ("SUB","Silver",100,2,"2% bonus points"), ("SUB","Gold",250,5,"5% bonus points, cash rewards"), ("SUB","Platinum",500,10,"10% bonus points, top cash rewards"),
])
con.executemany("INSERT INTO schemes (dealer_level,name,buy_qty,free_qty) VALUES (?,?,?,?)", [
    ("STATE","50+2 Bulk Offer",50,2), ("MANDAL","15+1 Offer",15,1), ("SUB","10+1 Offer",10,1),
])
con.executemany("INSERT INTO rewards (title,reward_type,points_required,min_tier) VALUES (?,?,?,?)", [
    ("Gift voucher Rs.500","VOUCHER",500,"Member"), ("Gift voucher Rs.1000","VOUCHER",1000,"Silver"),
    ("Cash Rs.2500","CASH",2500,"Gold"), ("Cash Rs.5000","CASH",5000,"Platinum"),
])
con.commit()
print("Database ready:", DB)
