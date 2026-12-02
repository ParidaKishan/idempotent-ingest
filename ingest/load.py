# loads the csv exports from data/inbox into the warehouse
# idea: never count anything twice, even if the source resends files
#   - hash each file, skip if we've seen that hash before (load_audit table)
#   - orders are keyed on (order_id, updated_at) so a re-exported file with
#     the same rows in a diff order still won't duplicate
#   - materials only get overwritten by a NEWER export
import argparse
import csv
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INBOX = ROOT / "data" / "inbox"
DB = ROOT / "data" / "warehouse.duckdb"

TABLES = [
    """CREATE TABLE IF NOT EXISTS load_audit (
        file_hash VARCHAR PRIMARY KEY,
        file_name VARCHAR NOT NULL,
        source VARCHAR NOT NULL,
        row_count INTEGER NOT NULL,
        loaded_at VARCHAR NOT NULL
    )""",
    # every version of every order we've received
    """CREATE TABLE IF NOT EXISTS raw_shop_orders (
        order_id VARCHAR NOT NULL,
        customer_id VARCHAR NOT NULL,
        material_id VARCHAR NOT NULL,
        quantity INTEGER NOT NULL,
        status VARCHAR NOT NULL,
        order_date VARCHAR NOT NULL,
        updated_at VARCHAR NOT NULL,
        _file_hash VARCHAR NOT NULL,
        _loaded_at VARCHAR NOT NULL,
        PRIMARY KEY (order_id, updated_at)
    )""",
    """CREATE TABLE IF NOT EXISTS raw_sap_materials (
        material_id VARCHAR PRIMARY KEY,
        description VARCHAR NOT NULL,
        unit_price DOUBLE NOT NULL,
        updated_at VARCHAR NOT NULL,
        _file_hash VARCHAR NOT NULL,
        _loaded_at VARCHAR NOT NULL
    )""",
]


def connect(path, engine="auto"):
    # duckdb if it's installed, otherwise sqlite (tests use sqlite)
    if engine != "sqlite":
        try:
            import duckdb
            return duckdb.connect(str(path))
        except ImportError:
            if engine == "duckdb":
                raise
    con = sqlite3.connect(str(path))
    con.isolation_level = None  # handle BEGIN/COMMIT ourselves
    return con


def init_schema(con):
    for t in TABLES:
        con.execute(t)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def source_of(name):
    if name.startswith("shop_orders_"):
        return "shop_orders"
    if name.startswith("sap_materials_"):
        return "sap_materials"
    raise ValueError("don't know what this file is: " + name)


def seen(con, h):
    return con.execute("SELECT 1 FROM load_audit WHERE file_hash = ?", [h]).fetchone() is not None


def load_orders(con, rows, h, ts):
    for r in rows:
        con.execute(
            "INSERT INTO raw_shop_orders VALUES (?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT (order_id, updated_at) DO NOTHING",
            [r["order_id"], r["customer_id"], r["material_id"], int(r["quantity"]),
             r["status"], r["order_date"], r["updated_at"], h, ts])


def load_materials(con, rows, h, ts):
    # SAP sometimes has the same material twice in one file -> keep the newest
    newest = {}
    for r in rows:
        m = r["material_id"]
        if m not in newest or r["updated_at"] > newest[m]["updated_at"]:
            newest[m] = r

    for r in newest.values():
        con.execute(
            "INSERT INTO raw_sap_materials VALUES (?,?,?,?,?,?) "
            "ON CONFLICT (material_id) DO UPDATE SET "
            "description = excluded.description, unit_price = excluded.unit_price, "
            "updated_at = excluded.updated_at, _file_hash = excluded._file_hash, "
            "_loaded_at = excluded._loaded_at "
            "WHERE excluded.updated_at > raw_sap_materials.updated_at",  # older export can't win
            [r["material_id"], r["description"], float(r["unit_price"]), r["updated_at"], h, ts])


def load_file(con, path):
    path = Path(path)
    h = sha(path)
    if seen(con, h):
        return "skipped"

    src = source_of(path.name)
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")

    con.execute("BEGIN TRANSACTION")
    try:
        if src == "shop_orders":
            load_orders(con, rows, h, ts)
        else:
            load_materials(con, rows, h, ts)
        con.execute("INSERT INTO load_audit VALUES (?,?,?,?,?)", [h, path.name, src, len(rows), ts])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")  # all or nothing per file
        raise
    # print(f"loaded {len(rows)} rows from {path.name}")
    return "loaded"


def load_inbox(con, inbox):
    # materials first so orders can join to them, then by name (= date order)
    # TODO: sort on the date in the filename instead of relying on the name
    files = sorted(Path(inbox).glob("*.csv"), key=lambda p: (not p.name.startswith("sap_"), p.name))
    return {p.name: load_file(con, p) for p in files}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--inbox", default=INBOX)
    ap.add_argument("--db", default=DB)
    ap.add_argument("--engine", default="auto", choices=["auto", "duckdb", "sqlite"])
    a = ap.parse_args()

    con = connect(a.db, a.engine)
    init_schema(con)
    for name, res in load_inbox(con, a.inbox).items():
        print(f"{res:>8}  {name}")
    con.close()
