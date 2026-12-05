import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))
import run_experiments


class TestRetailDWReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data_dir = os.path.join(ROOT, "data", "raw")
        cls.tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        cls.tmp.close()
        cls.conn = run_experiments.build_sqlite_db(cls.data_dir, cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()
        if os.path.exists(cls.tmp.name):
            os.remove(cls.tmp.name)

    def test_row_counts(self):
        cur = self.conn.cursor()
        expected = {
            "oltp_categories": 8,
            "oltp_brands": 12,
            "oltp_products": 160,
            "oltp_stores": 3,
            "oltp_customers": 6200,
            "oltp_orders": 6000,
            "oltp_order_items": 10060,
            "oltp_payments": 6259,
            "dim_date": 731,
            "fact_sales": 10060,
        }
        for tbl, count in expected.items():
            self.assertEqual(cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0], count)

    def test_kpis_match(self):
        cur = self.conn.cursor()
        comp_orders, rev, prof = cur.execute("""
            SELECT COUNT(DISTINCT order_id), SUM(gross_revenue), SUM(gross_profit)
            FROM fact_sales WHERE order_status = 'Completed'
        """).fetchone()
        self.assertEqual(comp_orders, 5523)
        self.assertEqual(rev, 25_423_149_700)
        self.assertEqual(prof, 3_302_899_700)
        self.assertEqual(round(rev / comp_orders), 4_603_141)
        self.assertAlmostEqual(prof / rev * 100, 12.99, places=2)

    def test_repeat_customer_rate(self):
        cur = self.conn.cursor()
        rows = cur.execute("""
            SELECT customer_key, COUNT(DISTINCT order_id)
            FROM fact_sales WHERE order_status = 'Completed'
            GROUP BY customer_key
        """).fetchall()
        total_cust = len(rows)
        repeat_cust = sum(1 for _, c in rows if c >= 2)
        self.assertEqual(total_cust, 3445)
        self.assertEqual(repeat_cust, 1415)
        self.assertAlmostEqual(repeat_cust / total_cust * 100, 41.07, places=2)

    def test_payment_join_trap(self):
        cur = self.conn.cursor()
        trap = cur.execute("""
            SELECT SUM(oi.line_revenue)
            FROM oltp_orders o
            JOIN oltp_order_items oi ON o.order_id = oi.order_id
            JOIN oltp_payments p ON o.order_id = p.order_id
            WHERE o.order_status = 'Completed'
        """).fetchone()[0]
        self.assertEqual(trap, 27_223_548_400)


if __name__ == "__main__":
    unittest.main()
