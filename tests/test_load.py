import csv
import shutil
import tempfile
import unittest
from pathlib import Path

from ingest.load import connect, init_schema, load_file, load_inbox
from scripts.generate_data import generate


class TestLoader(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.inbox = self.tmp / "inbox"
        generate(self.inbox)
        self.con = connect(self.tmp / "t.db", engine="sqlite")
        init_schema(self.con)

    def tearDown(self):
        self.con.close()
        shutil.rmtree(self.tmp)

    def count(self, sql):
        return self.con.execute(sql).fetchone()[0]

    def test_first_load(self):
        load_inbox(self.con, self.inbox)
        self.assertEqual(self.count("SELECT COUNT(*) FROM raw_sap_materials"), 5)
        self.assertEqual(self.count("SELECT COUNT(DISTINCT order_id) FROM raw_shop_orders"), 70)

    def test_rerun_does_nothing(self):
        load_inbox(self.con, self.inbox)
        n = self.count("SELECT COUNT(*) FROM raw_shop_orders")
        res = load_inbox(self.con, self.inbox)
        self.assertEqual(set(res.values()), {"skipped"})
        self.assertEqual(self.count("SELECT COUNT(*) FROM raw_shop_orders"), n)

    def test_resent_file_skipped(self):
        res = load_inbox(self.con, self.inbox)
        self.assertEqual(res["shop_orders_2024-01-02_RESENT.csv"], "skipped")
        self.assertEqual(self.count("SELECT COUNT(*) FROM load_audit"), 3)

    def test_reexport_with_different_hash(self):
        # same rows, different order -> new hash, so the file loads, but nothing new lands
        load_inbox(self.con, self.inbox)
        n = self.count("SELECT COUNT(*) FROM raw_shop_orders")
        with (self.inbox / "shop_orders_2024-01-02.csv").open(newline="") as f:
            rows = list(csv.reader(f))
        p = self.inbox / "shop_orders_2024-01-02_REEXPORT.csv"
        with p.open("w", newline="") as f:
            csv.writer(f).writerows([rows[0]] + rows[:0:-1])
        self.assertEqual(load_file(self.con, p), "loaded")
        self.assertEqual(self.count("SELECT COUNT(*) FROM raw_shop_orders"), n)

    def test_changed_orders_keep_history(self):
        load_inbox(self.con, self.inbox)
        n = self.count("SELECT COUNT(*) FROM (SELECT order_id FROM raw_shop_orders "
                       "GROUP BY order_id HAVING COUNT(*) > 1) t")
        self.assertEqual(n, 10)

    def test_old_sap_export_cant_overwrite(self):
        load_inbox(self.con, self.inbox)
        hdr = ["material_id", "description", "unit_price", "updated_at"]
        for name, price, ts in [("sap_materials_2024-01-03.csv", "0.55", "2024-01-03T06:00:00"),
                                ("sap_materials_2023-12-31.csv", "0.30", "2023-12-31T06:00:00")]:
            with (self.inbox / name).open("w", newline="") as f:
                w = csv.writer(f)
                w.writerow(hdr)
                w.writerow(["M-100", "Steel bolt M8", price, ts])
            load_file(self.con, self.inbox / name)   # newer first, then the older one
        price = self.count("SELECT unit_price FROM raw_sap_materials WHERE material_id = 'M-100'")
        self.assertEqual(price, 0.55)


if __name__ == "__main__":
    unittest.main()
