from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from time import perf_counter
from typing import Any, Optional

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DB_PATH = ROOT / "database" / "olist.db"
RESULTS_DIR = ROOT / "results" / "seller"

STATES = [
    "All", "AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA",
    "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO",
    "RR", "RS", "SC", "SE", "SP", "TO",
]
ERRORS = (ValueError, OSError, sqlite3.Error, pd.errors.DatabaseError)


def _format_currency(value: Any) -> str:
    try:
        if pd.isna(value):
            return "R$ 0.00"
        return f"R$ {float(value):,.2f}"
    except (TypeError, ValueError):
        return "R$ 0.00"


def _query_df(sql: str, params: tuple[Any, ...] = ()) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as con:
        return pd.read_sql_query(sql, con, params=params)


@st.cache_data(ttl=300)
def get_seller_overview() -> dict[str, Any]:
    sql = """
    SELECT
        COUNT(DISTINCT s.seller_id) AS total_sellers,
        COUNT(DISTINCT g.state) AS active_states,
        COUNT(DISTINCT g.city) AS active_cities,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        COALESCE(SUM(oi.price), 0.0) AS total_gmv,
        COALESCE(SUM(oi.freight_value), 0.0) AS total_freight,
        COALESCE(AVG(r.review_score), 0.0) AS avg_review_score
    FROM seller s
    LEFT JOIN geolocation g ON s.zip_code_prefix = g.zip_code_prefix
    LEFT JOIN order_item oi ON s.seller_id = oi.seller_id
    LEFT JOIN review r ON oi.order_id = r.order_id
    """
    df = _query_df(sql)
    return df.iloc[0].to_dict() if not df.empty else {}


@st.cache_data(ttl=300)
def get_state_distribution() -> pd.DataFrame:
    sql = """
    SELECT
        COALESCE(g.state, 'Unknown') AS state,
        COUNT(DISTINCT s.seller_id) AS seller_count,
        COUNT(DISTINCT oi.order_id) AS order_count,
        COALESCE(SUM(oi.price), 0.0) AS gmv,
        COALESCE(AVG(oi.freight_value), 0.0) AS avg_freight
    FROM seller s
    LEFT JOIN geolocation g ON s.zip_code_prefix = g.zip_code_prefix
    LEFT JOIN order_item oi ON s.seller_id = oi.seller_id
    GROUP BY COALESCE(g.state, 'Unknown')
    ORDER BY seller_count DESC, gmv DESC
    """
    return _query_df(sql)


def search_sellers(
    prefix: str = "",
    state: Optional[str] = None,
    city: Optional[str] = None,
    sort_by: str = "gmv",
    page: int = 1,
    page_size: int = 20,
) -> pd.DataFrame:
    conditions = []
    params: list[Any] = []

    if prefix:
        conditions.append("s.seller_id LIKE ?")
        params.append(f"{prefix}%")
    if state:
        conditions.append("g.state = ?")
        params.append(state)
    if city:
        conditions.append("LOWER(g.city) = LOWER(?)")
        params.append(city)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    order_map = {
        "gmv": "total_gmv DESC, total_orders DESC",
        "orders": "total_orders DESC, total_gmv DESC",
        "items": "total_items DESC, total_gmv DESC",
        "rating": "avg_review_score DESC, total_orders DESC",
    }
    order_clause = order_map.get(sort_by, "total_gmv DESC")
    offset = (max(1, page) - 1) * page_size

    sql = f"""
    SELECT
        s.seller_id,
        s.zip_code_prefix,
        g.city,
        g.state,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        COUNT(oi.order_item_id) AS total_items,
        COALESCE(SUM(oi.price), 0.0) AS total_gmv,
        COALESCE(SUM(oi.freight_value), 0.0) AS total_freight,
        ROUND(AVG(r.review_score), 2) AS avg_review_score
    FROM seller s
    LEFT JOIN geolocation g ON s.zip_code_prefix = g.zip_code_prefix
    LEFT JOIN order_item oi ON s.seller_id = oi.seller_id
    LEFT JOIN review r ON oi.order_id = r.order_id
    {where_clause}
    GROUP BY s.seller_id, s.zip_code_prefix, g.city, g.state
    ORDER BY {order_clause}
    LIMIT ? OFFSET ?
    """
    params.extend([page_size, offset])
    return _query_df(sql, tuple(params))


def get_seller_detail(seller_id: str) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    summary_sql = """
    SELECT
        s.seller_id,
        s.zip_code_prefix,
        g.city,
        g.state,
        g.avg_lat,
        g.avg_lng,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        COUNT(oi.order_item_id) AS total_items,
        COUNT(DISTINCT oi.product_id) AS unique_products,
        COALESCE(SUM(oi.price), 0.0) AS total_gmv,
        COALESCE(SUM(oi.freight_value), 0.0) AS total_freight,
        ROUND(AVG(r.review_score), 2) AS avg_review_score,
        SUM(CASE WHEN o.order_status = 'delivered' THEN 1 ELSE 0 END) AS delivered_items,
        SUM(
            CASE
                WHEN o.order_delivered_carrier_date IS NOT NULL
                 AND oi.shipping_limit_date IS NOT NULL
                 AND o.order_delivered_carrier_date > oi.shipping_limit_date
                THEN 1 ELSE 0
            END
        ) AS late_carrier_handoffs
    FROM seller s
    LEFT JOIN geolocation g ON s.zip_code_prefix = g.zip_code_prefix
    LEFT JOIN order_item oi ON s.seller_id = oi.seller_id
    LEFT JOIN orders o ON oi.order_id = o.order_id
    LEFT JOIN review r ON o.order_id = r.order_id
    WHERE s.seller_id = ?
    GROUP BY s.seller_id, s.zip_code_prefix, g.city, g.state, g.avg_lat, g.avg_lng
    """

    category_sql = """
    SELECT
        COALESCE(pc.product_category_name_english, p.product_category_name, 'uncategorized') AS category,
        COUNT(oi.order_item_id) AS items_sold,
        COUNT(DISTINCT oi.order_id) AS orders_count,
        COALESCE(SUM(oi.price), 0.0) AS category_gmv,
        COALESCE(AVG(oi.freight_value), 0.0) AS avg_freight
    FROM order_item oi
    JOIN product p ON oi.product_id = p.product_id
    LEFT JOIN product_category pc ON p.product_category_name = pc.product_category_name
    WHERE oi.seller_id = ?
    GROUP BY category
    ORDER BY category_gmv DESC
    LIMIT 10
    """

    recent_orders_sql = """
    SELECT
        oi.order_id,
        oi.order_item_id,
        o.order_status,
        o.order_purchase_timestamp,
        oi.shipping_limit_date,
        o.order_delivered_carrier_date,
        oi.price,
        oi.freight_value
    FROM order_item oi
    JOIN orders o ON oi.order_id = o.order_id
    WHERE oi.seller_id = ?
    ORDER BY o.order_purchase_timestamp DESC
    LIMIT 20
    """
    return (
        _query_df(summary_sql, (seller_id,)),
        _query_df(category_sql, (seller_id,)),
        _query_df(recent_orders_sql, (seller_id,)),
    )


def _init_state() -> None:
    defaults = {
        "seller_filters": ("", "All", "", "gmv", 20),
        "seller_page": 1,
        "seller_snapshot": None,
        "seller_selected": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def _move_page(delta: int) -> None:
    st.session_state.seller_page = max(1, st.session_state.seller_page + delta)
    st.session_state.seller_selected = None


def _load_seller_page() -> tuple[pd.DataFrame, float]:
    prefix, state, city, sort_by, size = st.session_state.seller_filters
    page = st.session_state.seller_page
    key = (prefix, state, city, sort_by, size, page)
    snapshot = st.session_state.seller_snapshot
    if snapshot is not None and snapshot[0] == key:
        return snapshot[1], snapshot[2]

    start = perf_counter()
    df = search_sellers(
        prefix=prefix,
        state=None if state == "All" else state,
        city=city or None,
        sort_by=sort_by,
        page=page,
        page_size=size,
    )
    elapsed = (perf_counter() - start) * 1000
    st.session_state.seller_snapshot = (key, df, elapsed)
    return df, elapsed


def _render_seller_detail(seller_id: str) -> None:
    st.divider()
    st.subheader("Seller Performance & Fulfillment Detail")
    summary_df, cat_df, recent_df = get_seller_detail(seller_id)
    if summary_df.empty:
        st.warning("Selected seller was not found in the database.")
        return

    s = summary_df.iloc[0]
    st.code(seller_id, language=None)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total GMV", _format_currency(s.total_gmv))
    c2.metric("Total Orders", f"{int(s.total_orders):,}")
    c3.metric("Unique Products", f"{int(s.unique_products):,}")
    avg_score = f"{float(s.avg_review_score):.2f} / 5.0" if pd.notna(s.avg_review_score) else "N/A"
    c4.metric("Avg Review Score", avg_score)

    left, right = st.columns(2)
    with left:
        st.markdown("**Seller Location (3NF Geolocation)**")
        st.write(f"City / State: {s.city or 'N/A'}, {s.state or 'N/A'}")
        st.write(f"ZIP Code Prefix: {s.zip_code_prefix}")
        if pd.notna(s.avg_lat) and pd.notna(s.avg_lng):
            st.write(f"Coordinates: ({float(s.avg_lat):.4f}, {float(s.avg_lng):.4f})")
    with right:
        st.markdown("**Fulfillment & Freight Summary**")
        st.write(f"Total Items Sold: {int(s.total_items):,} (Delivered: {int(s.delivered_items):,})")
        st.write(f"Total Freight Collected: {_format_currency(s.total_freight)}")
        st.write(f"Late Carrier Handoffs: {int(s.late_carrier_handoffs):,}")

    st.markdown("#### Top Categories Sold by Seller")
    if cat_df.empty:
        st.info("No product category records for this seller.")
    else:
        st.dataframe(
            cat_df,
            hide_index=True,
            use_container_width=True,
            column_config={
                "category": "Category (English)",
                "items_sold": "Items Sold",
                "orders_count": "Orders",
                "category_gmv": st.column_config.NumberColumn("GMV (BRL)", format="R$ %.2f"),
                "avg_freight": st.column_config.NumberColumn("Avg Freight (BRL)", format="R$ %.2f"),
            },
        )

    st.markdown("#### Recent Order Items (Latest 20)")
    if recent_df.empty:
        st.info("No order items recorded for this seller.")
    else:
        st.dataframe(
            recent_df,
            hide_index=True,
            use_container_width=True,
            column_config={
                "order_id": "Order ID",
                "order_item_id": "Item #",
                "order_status": "Status",
                "order_purchase_timestamp": "Purchase Time",
                "shipping_limit_date": "Shipping Limit",
                "order_delivered_carrier_date": "Carrier Handoff",
                "price": st.column_config.NumberColumn("Price (BRL)", format="R$ %.2f"),
                "freight_value": st.column_config.NumberColumn("Freight (BRL)", format="R$ %.2f"),
            },
        )


def _render_directory_tab() -> None:
    st.subheader("Seller Directory & Search")
    prefix, state, city, sort_by, size = st.session_state.seller_filters

    with st.form("seller_search_form"):
        c1, c2, c3, c4, c5 = st.columns([2.5, 1, 1.8, 1.4, 1])
        prefix_in = c1.text_input("Seller ID / Prefix", value=prefix, max_chars=32)
        state_in = c2.selectbox("State", STATES, index=STATES.index(state))
        city_in = c3.text_input("City (exact)", value=city)
        sort_options = ["gmv", "orders", "items", "rating"]
        sort_in = c4.selectbox(
            "Sort By",
            sort_options,
            index=sort_options.index(sort_by),
            format_func=lambda x: {
                "gmv": "Total GMV",
                "orders": "Total Orders",
                "items": "Items Sold",
                "rating": "Review Score",
            }[x],
        )
        size_in = c5.selectbox("Rows", [10, 20, 50, 100], index=[10, 20, 50, 100].index(size))
        submitted = st.form_submit_button("Search Sellers", type="primary", use_container_width=True)

    if submitted:
        st.session_state.seller_filters = (
            prefix_in.strip(),
            state_in,
            city_in.strip(),
            sort_in,
            size_in,
        )
        st.session_state.seller_page = 1
        st.session_state.seller_selected = None
        st.session_state.seller_snapshot = None

    try:
        df, elapsed = _load_seller_page()
    except ERRORS as exc:
        st.error(f"Seller query failed: {exc}")
        return

    page = st.session_state.seller_page
    size = st.session_state.seller_filters[4]
    st.caption(f"Page {page} | {len(df)} row(s) | Query latency: {elapsed:.2f} ms")

    if df.empty:
        st.info("No sellers matched your filter criteria.")
    else:
        st.dataframe(
            df,
            hide_index=True,
            use_container_width=True,
            column_config={
                "seller_id": "Seller ID",
                "zip_code_prefix": "ZIP Prefix",
                "city": "City",
                "state": "State",
                "total_orders": "Orders",
                "total_items": "Items",
                "total_gmv": st.column_config.NumberColumn("GMV (BRL)", format="R$ %.2f"),
                "total_freight": st.column_config.NumberColumn("Freight (BRL)", format="R$ %.2f"),
                "avg_review_score": st.column_config.NumberColumn("Avg Score", format="%.2f"),
            },
        )

    b1, b2, b3 = st.columns(3)
    b1.button("Previous", disabled=(page == 1), on_click=_move_page, args=(-1,), key="seller_prev")
    b2.button("Next", disabled=(len(df) < size), on_click=_move_page, args=(1,), key="seller_next")
    if b3.button("Refresh", key="seller_refresh"):
        st.session_state.seller_snapshot = None
        st.rerun()

    if not df.empty:
        with st.form("seller_select_form"):
            selected = st.selectbox("Select a Seller to Inspect", df["seller_id"].tolist(), index=None)
            opened = st.form_submit_button("View Seller Details")
        if opened:
            if selected is None:
                st.warning("Please select a seller first.")
            else:
                st.session_state.seller_selected = selected

    if st.session_state.seller_selected is not None:
        try:
            _render_seller_detail(st.session_state.seller_selected)
        except ERRORS as exc:
            st.error(f"Failed to load seller detail: {exc}")


def _render_regional_tab() -> None:
    st.subheader("Regional Seller Concentration & GMV by State")
    try:
        state_df = get_state_distribution()
    except ERRORS as exc:
        st.error(f"Failed to load regional distribution: {exc}")
        return

    if state_df.empty:
        st.info("No regional seller data available.")
        return

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Top 10 States by Seller Count**")
        top_sellers = state_df.head(10).set_index("state")["seller_count"]
        st.bar_chart(top_sellers)
    with c2:
        st.markdown("**Top 10 States by GMV (BRL)**")
        top_gmv = state_df.sort_values("gmv", ascending=False).head(10).set_index("state")["gmv"]
        st.bar_chart(top_gmv)

    st.dataframe(
        state_df,
        hide_index=True,
        use_container_width=True,
        column_config={
            "state": "State",
            "seller_count": "Sellers",
            "order_count": "Orders",
            "gmv": st.column_config.NumberColumn("Total GMV (BRL)", format="R$ %.2f"),
            "avg_freight": st.column_config.NumberColumn("Avg Freight (BRL)", format="R$ %.2f"),
        },
    )


def _render_artifacts_tab() -> None:
    st.subheader("Offline Seller Analysis Charts & Tables (results/seller/)")
    if not RESULTS_DIR.is_dir():
        st.info("Directory `results/seller/` was not found. Run `modules/seller/seller_analysis.py` first.")
        return

    png_files = sorted(RESULTS_DIR.glob("*.png"))
    csv_files = sorted(RESULTS_DIR.glob("*.csv"))

    if not png_files and not csv_files:
        st.info("No PNG charts or CSV exports found in `results/seller/`.")
        return

    if png_files:
        st.markdown("#### Generated Analysis Charts")
        cols = st.columns(2)
        for idx, img_path in enumerate(png_files):
            with cols[idx % 2]:
                st.image(str(img_path), caption=img_path.name, use_container_width=True)

    if csv_files:
        st.markdown("#### Exported Summary Tables")
        for csv_path in csv_files:
            with st.expander(f"Preview: {csv_path.name}", expanded=False):
                try:
                    csv_df = pd.read_csv(csv_path)
                    st.dataframe(csv_df, hide_index=True, use_container_width=True)
                except Exception as exc:
                    st.warning(f"Could not read {csv_path.name}: {exc}")


def render_seller() -> None:
    _init_state()
    st.title("Seller Management & Analytics")
    st.caption("Module A — 3NF Seller Directory, Regional Distribution, Fulfillment KPIs & Offline Analysis")

    if not DB_PATH.is_file():
        st.error("Missing `database/olist.db`. Run `python database/load_to_sqlite.py` first.")
        return

    try:
        overview = get_seller_overview()
    except ERRORS as exc:
        st.error(f"Database connection error: {exc}")
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Sellers", f"{int(overview.get('total_sellers') or 0):,}")
    m2.metric("Active States / Cities", f"{int(overview.get('active_states') or 0)} / {int(overview.get('active_cities') or 0)}")
    m3.metric("Total Seller GMV", _format_currency(overview.get("total_gmv")))
    avg_rating = float(overview.get("avg_review_score") or 0.0)
    m4.metric("Avg Seller Rating", f"{avg_rating:.2f} / 5.0" if avg_rating > 0 else "N/A")

    tab_dir, tab_geo, tab_art = st.tabs(
        ["Seller Directory & Detail", "Regional Distribution", "Analysis Charts & CSVs"]
    )

    with tab_dir:
        _render_directory_tab()
    with tab_geo:
        _render_regional_tab()
    with tab_art:
        _render_artifacts_tab()


render_seller()