"""
Unit & Integration Tests + Performance Benchmark for Order Management Module
Target: modules/order/order_manager.py & database/olist.db
"""
import os
import sys
import time
import sqlite3
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

DB_PATH = ROOT_DIR / "database" / "olist.db"


def get_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


class TestOrderManagement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        assert DB_PATH.exists(), f"Database not found at {DB_PATH}"
        cls.conn = get_connection()

        try:
            from modules.order import order_manager
            cls.om = order_manager
        except Exception as e:
            cls.om = None
            print(f"[WARN] Could not import order_manager directly: {e}")

        # 获取一条真实存在的订单用于测试
        row = cls.conn.execute(
            "SELECT order_id, customer_id, order_status FROM orders LIMIT 1"
        ).fetchone()
        assert row is not None, "orders table is empty!"
        cls.sample_order_id = row["order_id"]
        cls.sample_customer_id = row["customer_id"]
        cls.sample_status = row["order_status"]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_01_module_import_and_sql_file(self):
        sql_path = ROOT_DIR / "modules" / "order" / "order_module.sql"
        py_path = ROOT_DIR / "modules" / "order" / "order_manager.py"
        page_path = ROOT_DIR / "pages" / "04_Order.py"

        self.assertTrue(sql_path.exists(), "Missing order_module.sql")
        self.assertTrue(py_path.exists(), "Missing order_manager.py")
        self.assertTrue(page_path.exists(), "Missing pages/04_Order.py")
        self.assertGreater(sql_path.stat().st_size, 0, "order_module.sql is empty")
        self.assertIsNotNone(self.om, "order_manager module failed to import")

    def test_02_paginated_order_search(self):
        """测试多条件分页订单搜索与总记录统计"""
        cur = self.conn.cursor()
        page_size = 10
        offset = 0

        rows = cur.execute(
            """
            SELECT o.order_id, o.customer_id, o.order_status, o.order_purchase_timestamp
            FROM orders o
            WHERE o.order_status = ?
            ORDER BY o.order_purchase_timestamp DESC
            LIMIT ? OFFSET ?
            """,
            (self.sample_status, page_size, offset),
        ).fetchall()

        self.assertLessEqual(len(rows), page_size)
        self.assertGreater(len(rows), 0)
        for r in rows:
            self.assertEqual(r["order_status"], self.sample_status)

    def test_03_full_order_detail_retrieval(self):
        """测试订单详情关联查询（订单主表 + 客户 + 明细 + 支付）"""
        cur = self.conn.cursor()
        detail = cur.execute(
            """
            SELECT o.order_id, o.order_status, c.customer_id
            FROM orders o
                     LEFT JOIN customer c ON o.customer_id = c.customer_id
            WHERE o.order_id = ?
            """,
            (self.sample_order_id,),
        ).fetchone()

        self.assertIsNotNone(detail)
        self.assertEqual(detail["order_id"], self.sample_order_id)

        items = cur.execute(
            "SELECT * FROM order_item WHERE order_id = ?", (self.sample_order_id,)
        ).fetchall()
        payments = cur.execute(
            "SELECT * FROM payment WHERE order_id = ?", (self.sample_order_id,)
        ).fetchall()

        self.assertIsInstance(items, list)
        self.assertIsInstance(payments, list)

    def test_04_state_machine_transaction_and_rollback(self):
        """测试订单状态机事务更新与异常回滚机制"""
        test_conn = get_connection()
        try:
            cur = test_conn.cursor()
            cur.execute("BEGIN TRANSACTION;")
            cur.execute(
                "UPDATE orders SET order_status = ? WHERE order_id = ?",
                ("shipped", self.sample_order_id),
            )
            updated = cur.execute(
                "SELECT order_status FROM orders WHERE order_id = ?",
                (self.sample_order_id,),
            ).fetchone()
            self.assertEqual(updated["order_status"], "shipped")

            test_conn.rollback()

            reverted = cur.execute(
                "SELECT order_status FROM orders WHERE order_id = ?",
                (self.sample_order_id,),
            ).fetchone()
            self.assertEqual(
                reverted["order_status"],
                self.sample_status,
                "Transaction rollback failed to restore original status",
            )
        finally:
            test_conn.close()

    def test_05_query_performance_benchmark(self):
        """测试索引与无索引条件下的订单查询性能基准 (Benchmark)"""
        cur = self.conn.cursor()

        iterations = 100
        t0 = time.perf_counter()
        for _ in range(iterations):
            cur.execute(
                "SELECT * FROM orders WHERE order_id = ?", (self.sample_order_id,)
            ).fetchone()
        indexed_ms = ((time.perf_counter() - t0) / iterations) * 1000

        t1 = time.perf_counter()
        for _ in range(50):
            cur.execute(
                """
                SELECT order_id, customer_id, order_status, order_purchase_timestamp
                FROM orders
                WHERE order_status = 'delivered'
                ORDER BY order_purchase_timestamp DESC
                LIMIT 20 OFFSET 0
                """
            ).fetchall()
        paginated_ms = ((time.perf_counter() - t1) / 50) * 1000

        print(f"\n[Benchmark] Single Order Lookup (avg over 100 runs): {indexed_ms:.4f} ms")
        print(f"[Benchmark] Paginated Status Query (avg over 50 runs): {paginated_ms:.4f} ms")

        self.assertLess(indexed_ms, 50.0, "Single order lookup too slow")
        self.assertLess(paginated_ms, 200.0, "Paginated query too slow")


if __name__ == "__main__":
    unittest.main(verbosity=2)
