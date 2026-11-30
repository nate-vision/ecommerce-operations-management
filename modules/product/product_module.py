
"""SDSC5003 | Member C: read-only product services."""

from contextlib import closing
from functools import lru_cache
from pathlib import Path
import re
import sqlite3

import pandas as pd


# Project paths
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parents[1]

DB_PATH = PROJECT_ROOT / "database" / "olist.db"
SQL_PATH = BASE_DIR / "product_module.sql"


# Open database in read-only mode
def get_connection(db_path=DB_PATH):
    path = Path(db_path).resolve()

    if not path.is_file():
        raise FileNotFoundError(f"Database not found: {path}")

    return sqlite3.connect(
        path.as_uri() + "?mode=ro",
        uri=True
    )


# Read and load SQL queries
def _replace(sql, old, new):
    if sql.count(old) != 1:
        raise ValueError(f"Unexpected SQL format: {old!r}")

    return sql.replace(old, new)


@lru_cache(maxsize=1)
def load_queries():
    source = SQL_PATH.read_text(encoding="utf-8-sig")

    parts = re.split(
        r"(?m)^-- Q([1-4])\.\s*[^\n]*\n",
        source
    )

    if len(parts) != 9:
        raise ValueError(
            "Expected four numbered queries in product_module.sql"
        )

    queries = {
        int(parts[i]): parts[i + 1].strip()
        for i in range(1, len(parts), 2)
    }

    # Enable pagination for Q1
    queries[1] = _replace(
        queries[1],
        "LIMIT 20 OFFSET 0",
        "LIMIT :page_size OFFSET :offset"
    )

    return queries


# Validate product ID
def _id(value):
    value = str(value).strip().lower()

    if not re.fullmatch(r"[0-9a-f]{32}", value):
        raise ValueError(
            "Product ID must contain exactly 32 hexadecimal characters."
        )

    return value


# Validate pagination
def _page(page, page_size):
    if (
        type(page) is not int
        or type(page_size) is not int
        or page < 1
        or not 1 <= page_size <= 100
    ):
        raise ValueError("Invalid page or page size.")

    return {
        "page_size": page_size,
        "offset": (page - 1) * page_size
    }


# Execute read-only SQL and return DataFrame
def _read(sql, params=None, db_path=DB_PATH):
    with closing(get_connection(db_path)) as con:
        return pd.read_sql_query(
            sql,
            con,
            params=params or {}
        )


# Q1: Product list
def get_products(page=1, page_size=20, *, db_path=DB_PATH):
    return _read(
        load_queries()[1],
        _page(page, page_size),
        db_path
    )


# Search products by ID prefix or category
def search_products(
    prefix="",
    category=None,
    page=1,
    page_size=20,
    *,
    db_path=DB_PATH
):
    prefix = str(prefix).strip().lower()

    if not re.fullmatch(r"[0-9a-f]{0,32}", prefix):
        raise ValueError("Invalid product ID prefix.")

    params = _page(page, page_size)
    conditions = []

    if prefix:
        conditions.append("p.product_id LIKE :product_pattern")
        params["product_pattern"] = prefix + "%"

    if category and category != "All":
        conditions.append("""
            COALESCE(
                pc.product_category_name_english,
                p.product_category_name,
                'Uncategorized'
            ) = :category
        """)
        params["category"] = category

    sql = load_queries()[1]

    if conditions:
        marker = "ORDER BY p.product_id"

        if marker not in sql:
            raise ValueError("Product query format is unexpected.")

        sql = sql.replace(
            marker,
            "WHERE " + " AND ".join(conditions)
            + "\n" + marker,
            1
        )

    return _read(sql, params, db_path)


# Q2: Category analysis
def get_category_summary(*, db_path=DB_PATH):
    return _read(
        load_queries()[2],
        db_path=db_path
    )


# Get available categories without running the full Q2 sales aggregation.
def get_categories(*, db_path=DB_PATH):
    sql = """
        SELECT DISTINCT
            COALESCE(
                pc.product_category_name_english,
                p.product_category_name,
                'Uncategorized'
            ) AS category
        FROM product AS p
        LEFT JOIN product_category AS pc
            ON p.product_category_name = pc.product_category_name
        ORDER BY category
    """

    df = _read(sql, db_path=db_path)
    categories = df["category"].dropna().astype(str).tolist()

    return ["All"] + categories


# Q3: Best-selling products
def get_best_selling_products(*, db_path=DB_PATH):
    return _read(
        load_queries()[3],
        db_path=db_path
    )


# Q4: Product details
def get_product_details(product_id, *, db_path=DB_PATH):
    return _read(
        load_queries()[4],
        {"product_id": _id(product_id)},
        db_path
    )
