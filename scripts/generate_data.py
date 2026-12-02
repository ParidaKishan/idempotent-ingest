# makes fake source files in data/inbox so there's something to load
#   sap_materials_2024-01-01.csv       material master (5 parts)
#   shop_orders_2024-01-01.csv         day 1: 50 orders
#   shop_orders_2024-01-02.csv         day 2: 10 of those orders change + 20 new
#   shop_orders_2024-01-02_RESENT.csv  same as day 2, "resent" by the source
import csv
import random
import shutil
from pathlib import Path

INBOX = Path(__file__).resolve().parent.parent / "data" / "inbox"

MATERIALS = [
    ("M-100", "Steel bolt M8", 0.45),
    ("M-200", "Hex nut M8", 0.12),
    ("M-300", "Washer 8mm", 0.05),
    ("M-400", "Hinge, brushed steel", 3.90),
    ("M-500", "Cabinet handle", 6.50),
]
COLS = ["order_id", "customer_id", "material_id", "quantity", "status", "order_date", "updated_at"]


def write(inbox, name, header, rows):
    p = inbox / name
    with p.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    return p


def random_order(rng, i, day, status):
    return (f"O-{i:04d}", f"C-{rng.randint(1, 20):03d}", rng.choice(MATERIALS)[0],
            rng.randint(1, 20), status, day, day + "T18:00:00")


def generate(inbox=INBOX, seed=42):
    rng = random.Random(seed)  # fixed seed so the tests always see the same data
    inbox = Path(inbox)
    inbox.mkdir(parents=True, exist_ok=True)
    for old in inbox.glob("*.csv"):
        old.unlink()

    write(inbox, "sap_materials_2024-01-01.csv",
          ["material_id", "description", "unit_price", "updated_at"],
          [(m, d, p, "2024-01-01T06:00:00") for m, d, p in MATERIALS])

    day1 = [random_order(rng, i, "2024-01-01", "placed") for i in range(1, 51)]
    write(inbox, "shop_orders_2024-01-01.csv", COLS, day1)

    day2 = []
    for row in rng.sample(day1, 10):
        row = list(row)
        row[4] = rng.choice(["shipped", "cancelled"])
        row[6] = "2024-01-02T18:00:00"
        day2.append(tuple(row))
    for i in range(51, 71):
        o = list(random_order(rng, i, "2024-01-02", None))
        o[4] = rng.choice(["placed", "shipped", "delivered"])
        day2.append(tuple(o))
    p = write(inbox, "shop_orders_2024-01-02.csv", COLS, day2)

    shutil.copy(p, inbox / "shop_orders_2024-01-02_RESENT.csv")
    return sorted(f.name for f in inbox.glob("*.csv"))


if __name__ == "__main__":
    print(f"wrote {len(generate())} files to {INBOX}")
