
"""SDSC5003 | Member C: Product Management."""

from pathlib import Path
import sys
import re
import sqlite3

import pandas as pd
import streamlit as st
import altair as alt


# ============================================================
# 1. Project Configuration
# ============================================================

ROOT = Path(__file__).resolve().parents[1]

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from modules.product import product_module as pm


ERRORS = (
    ValueError,
    OSError,
    sqlite3.Error,
    pd.errors.DatabaseError
)


# ============================================================
# Cached data access
# The Olist coursework dataset is static. Cache query results
# for 10 minutes to avoid repeating SQL on every Streamlit rerun.
# The Refresh button below clears these caches.
# ============================================================

@st.cache_data(ttl=600, show_spinner=False)
def cached_get_categories():
    return pm.get_categories()


@st.cache_data(ttl=600, show_spinner=False)
def cached_get_category_summary():
    return pm.get_category_summary()


@st.cache_data(ttl=600, show_spinner=False)
def cached_get_best_selling_products():
    return pm.get_best_selling_products()


@st.cache_data(ttl=600, show_spinner=False)
def cached_search_products(prefix, category, page, page_size):
    return pm.search_products(
        prefix=prefix,
        category=category,
        page=page,
        page_size=page_size
    )


@st.cache_data(ttl=600, show_spinner=False)
def cached_get_product_details(product_id):
    return pm.get_product_details(product_id)


def clear_product_cache():
    cached_get_categories.clear()
    cached_get_category_summary.clear()
    cached_get_best_selling_products.clear()
    cached_search_products.clear()
    cached_get_product_details.clear()


# ============================================================
# 2. Session State
# ============================================================

def initial_state():

    defaults = {
        "prod_prefix": "",
        "prod_category": "All",
        "prod_page": 1,
        "prod_page_size": 20,
        "prod_selected": None
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value

    # Draft values shown in the controls; applied values drive the SQL query.
    draft_defaults = {
        "prod_prefix_input": st.session_state.prod_prefix,
        "prod_category_input": st.session_state.prod_category,
        "prod_page_size_input": st.session_state.prod_page_size
    }

    for key, value in draft_defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def clear_product_selection():

    st.session_state.prod_selected = None
    st.session_state.pop("prod_detail_select", None)
    st.session_state.pop("prod_detail_select_full_id", None)


def clear_product_prefix():

    # Clear the visible input and immediately remove the applied ID filter.
    st.session_state.prod_prefix = ""
    st.session_state.prod_prefix_input = ""
    st.session_state.prod_page = 1
    clear_product_selection()


def apply_product_search():

    # Apply the draft filters only when the Search button is clicked.
    st.session_state.prod_prefix = st.session_state.prod_prefix_input.strip()
    st.session_state.prod_category = st.session_state.prod_category_input
    st.session_state.prod_page_size = st.session_state.prod_page_size_input
    st.session_state.prod_page = 1
    clear_product_selection()


def move_page(delta):

    st.session_state.prod_page = max(
        1,
        st.session_state.prod_page + delta
    )

    clear_product_selection()


# ============================================================
# 3. Formatting Functions
# ============================================================

def format_brl_compact(amount):

    """Format BRL using K, M or B."""

    amount = float(amount or 0)
    abs_amount = abs(amount)

    if abs_amount >= 1_000_000_000:
        return f"R$ {amount / 1_000_000_000:,.2f}B"

    elif abs_amount >= 1_000_000:
        return f"R$ {amount / 1_000_000:,.2f}M"

    elif abs_amount >= 10_000:
        return f"R$ {amount / 1_000:,.2f}K"

    return f"R$ {amount:,.2f}"


def show_brl_metric(column, label, amount):

    amount = float(amount or 0)

    column.metric(
        label,
        format_brl_compact(amount),
        help=(
            f"Exact amount: R$ {amount:,.2f}\n"
            "Currency: Brazilian Real (BRL)."
        )
    )


def format_currency_table(df, column="sales_amount"):

    """Format currency values with thousand separators."""

    result = df.copy()

    if column in result.columns:
        result[column] = result[column].apply(
            lambda x: f"R$ {float(x):,.2f}"
        )

    return result


def show_table(df, config=None):

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True,
        column_config=config
    )


# ============================================================
# 4. Product Details
# ============================================================

def render_product_details(product_id):

    st.divider()
    st.subheader("Product Details")

    details = cached_get_product_details(product_id)

    if details.empty:
        st.warning("Product not found.")
        return

    d = details.iloc[0]

    st.code(product_id, language=None)

    # Key metrics
    cols = st.columns([1, 1, 1.5, 1])

    cols[0].metric(
        "Delivered Units Sold",
        f"{int(d.delivered_units_sold):,}"
    )

    cols[1].metric(
        "Delivered Orders",
        f"{int(d.delivered_orders):,}"
    )

    show_brl_metric(
        cols[2],
        "Sales Amount (BRL)",
        d.delivered_sales_amount
    )

    cols[3].metric(
        "Total Order Items",
        f"{int(d.total_order_items):,}"
    )

    st.caption(
        "Sales amount includes delivered item prices only, "
        "excluding freight."
    )

    # Product information
    st.markdown("**Product Information**")

    info = pd.DataFrame({
        "Field": [
            "Category",
            "Product name length",
            "Description length",
            "Photos quantity",
            "Weight (g)",
            "Length (cm)",
            "Height (cm)",
            "Width (cm)"
        ],

        "Value": [
            d.category,
            d.product_name_length,
            d.product_description_length,
            d.product_photos_qty,
            d.product_weight_g,
            d.product_length_cm,
            d.product_height_cm,
            d.product_width_cm
        ]
    })

    show_table(info)


# ============================================================
# 5. Product Catalog
# ============================================================

def render_catalog(categories):

    st.subheader("Product Catalog")

    # Keep all three filter controls aligned on the same horizontal line.
    st.markdown(
        """
        <style>
        /* Join the Product ID text input and its clear button into one control. */
        .st-key-prod_prefix_input [data-testid="stTextInput"] input {
            min-height: 3rem !important;
            border-top-right-radius: 0 !important;
            border-bottom-right-radius: 0 !important;
        }

        .st-key-prod_clear_prefix [data-testid="stButton"] button {
            width: 100% !important;
            min-height: 3rem !important;
            height: 3rem !important;
            padding: 0 !important;
            border: 1px solid rgba(128, 128, 128, 0.38) !important;
            border-left: 0 !important;
            border-radius: 0 0.75rem 0.75rem 0 !important;
            background: var(--secondary-background-color) !important;
            box-shadow: none !important;
            color: var(--text-color) !important;
        }

        .st-key-prod_clear_prefix [data-testid="stButton"] button:hover {
            background: rgba(128, 128, 128, 0.12) !important;
            color: var(--primary-color) !important;
        }

        .st-key-prod_clear_prefix [data-testid="stButton"] button p {
            font-size: 1.45rem !important;
            line-height: 1 !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    a, b, c = st.columns([2, 2, 1], gap="small")

    # Use matching label + control structures so all controls start at the same height.
    a.markdown("**Product ID / Prefix**")
    b.markdown("**Category**")
    c.markdown("**Rows per page**")

    input_col, clear_col = a.columns([1, 0.085], gap=0)

    input_col.text_input(
        "Product ID / Prefix",
        label_visibility="collapsed",
        max_chars=32,
        placeholder="Enter full or partial Product ID",
        key="prod_prefix_input"
    )

    # No help tooltip: the × icon itself communicates the clear action.
    clear_col.button(
        "×",
        key="prod_clear_prefix",
        on_click=clear_product_prefix,
        use_container_width=True
    )

    b.selectbox(
        "Category",
        categories,
        index=(
            categories.index(st.session_state.prod_category_input)
            if st.session_state.prod_category_input in categories
            else 0
        ),
        key="prod_category_input",
        label_visibility="collapsed"
    )

    c.selectbox(
        "Rows per page",
        [10, 20, 50, 100],
        index=[10, 20, 50, 100].index(
            st.session_state.prod_page_size_input
        ),
        key="prod_page_size_input",
        label_visibility="collapsed"
    )

    st.button(
        "Search",
        type="primary",
        key="prod_search_button",
        on_click=apply_product_search
    )

    # Search products
    try:

        df = cached_search_products(
            prefix=st.session_state.prod_prefix,
            category=st.session_state.prod_category,
            page=st.session_state.prod_page,
            page_size=st.session_state.prod_page_size
        )

    except ERRORS as exc:

        st.error(f"Product query failed: {exc}")
        return

    page = st.session_state.prod_page
    page_size = st.session_state.prod_page_size

    st.markdown("**Search Results**")

    st.caption(
        f"Page {page} | {len(df)} product(s) displayed"
    )

    if df.empty:

        st.info("No matching products found.")
        st.session_state.prod_selected = None

    else:

        # Display essential columns only
        product_columns = [
            "product_id",
            "category",
            "product_name_length",
            "product_description_length",
            "product_photos_qty",
            "product_weight_g"
        ]

        available_columns = [
            col for col in product_columns
            if col in df.columns
        ]

        display_df = df[available_columns].copy()

        show_table(
            display_df,
            {
                "product_id": st.column_config.TextColumn(
                    "Product ID",
                    width="large"
                ),
                "category": "Category",
                "product_name_length": "Name Length",
                "product_description_length": "Description Length",
                "product_photos_qty": "Photos",
                "product_weight_g": "Weight (g)"
            }
        )

    # Pagination
    a, b, c = st.columns(3)

    a.button(
        "Previous",
        disabled=page == 1,
        on_click=move_page,
        args=(-1,),
        key="prod_previous"
    )

    b.button(
        "Next",
        disabled=len(df) < page_size,
        on_click=move_page,
        args=(1,),
        key="prod_next"
    )

    c.button(
        "Refresh",
        key="prod_refresh",
        on_click=clear_product_cache
    )

    # Product selection
    if not df.empty:

        current_prefix = st.session_state.prod_prefix

        # Full Product ID: automatic selection
        if re.fullmatch(
            r"[0-9a-fA-F]{32}",
            current_prefix
        ):

            st.session_state.prod_selected = str(
                df.iloc[0]["product_id"]
            )

            st.success(
                "Exact Product ID matched. "
                "Product details are displayed below."
            )

        # Partial ID or category search
        else:

            selected = st.selectbox(
                "Select a product to view details",

                options=df["product_id"].tolist(),

                index=None,

                placeholder="Search or select a product...",

                # Show the complete Product ID, as requested.
                format_func=lambda pid: str(pid),

                # New key resets stale dropdown search state from the old label format.
                key="prod_detail_select_full_id"
            )

            st.session_state.prod_selected = selected

    # Display details automatically
    if st.session_state.prod_selected is not None:

        try:

            render_product_details(
                st.session_state.prod_selected
            )

        except ERRORS as exc:

            st.error(
                f"Product details failed: {exc}"
            )


# ============================================================
# 6. Category Management
# ============================================================

def render_categories():

    st.subheader("Category Management")

    df = cached_get_category_summary()

    if df.empty:
        st.info("No category data available.")
        return

    # Summary metrics
    cols = st.columns(4)

    cols[0].metric(
        "Categories",
        f"{len(df):,}"
    )

    cols[1].metric(
        "Products",
        f"{int(df.product_count.sum()):,}"
    )

    cols[2].metric(
        "Delivered Units Sold",
        f"{int(df.units_sold.sum()):,}"
    )

    show_brl_metric(
        cols[3],
        "Sales Amount (BRL)",
        df.sales_amount.sum()
    )

    # Horizontal bar chart
    st.markdown(
        "**Top 15 Categories by Sales Volume**"
    )

    chart_df = (
        df.nlargest(15, "units_sold")
        .copy()
    )

    # Leave extra room on the right for always-visible value labels.
    category_axis_max = max(
        int(chart_df["units_sold"].max()),
        1
    ) * 1.12

    category_base = alt.Chart(chart_df).encode(
        x=alt.X(
            "units_sold:Q",
            title="Delivered Units Sold",
            scale=alt.Scale(
                domain=[0, category_axis_max],
                nice=False
            ),
            axis=alt.Axis(
                format=",.0f",
                labelFontSize=12,
                titleFontSize=13
            )
        ),
        y=alt.Y(
            "category:N",
            title="Category",
            sort=alt.SortField(
                field="units_sold",
                order="descending"
            ),
            axis=alt.Axis(
                labelLimit=300,
                labelFontSize=12
            )
        )
    )

    category_bars = category_base.mark_bar().encode(
        tooltip=[
            alt.Tooltip(
                "category:N",
                title="Category"
            ),
            alt.Tooltip(
                "product_count:Q",
                title="Products",
                format=",.0f"
            ),
            alt.Tooltip(
                "units_sold:Q",
                title="Delivered Units Sold",
                format=",.0f"
            ),
            alt.Tooltip(
                "delivered_orders:Q",
                title="Delivered Orders",
                format=",.0f"
            ),
            alt.Tooltip(
                "sales_amount:Q",
                title="Sales Amount (BRL)",
                format=",.2f"
            )
        ]
    )

    # Static labels remain visible; tooltip provides additional detail on hover.
    category_labels = category_base.mark_text(
        align="left",
        baseline="middle",
        dx=6,
        fontSize=11,
        color="#334155",
        clip=False
    ).encode(
        text=alt.Text(
            "units_sold:Q",
            format=",.0f"
        )
    )

    category_chart = (
        alt.layer(category_bars, category_labels)
        .properties(height=480)
    )

    st.altair_chart(
        category_chart,
        use_container_width=True
    )

    # Category statistics table
    st.markdown("**Category Statistics**")

    display_df = format_currency_table(df)

    show_table(
        display_df,
        {
            "category": "Category",
            "product_count": "Products",
            "units_sold": "Units Sold",
            "delivered_orders": "Delivered Orders",
            "sales_amount": "Sales Amount (BRL)"
        }
    )

    st.caption(
        "Sales amount is based on delivered product prices, "
        "excluding freight."
    )


# ============================================================
# 7. Best-Selling Products
# ============================================================

def render_best_sellers():

    st.subheader("Best-Selling Products")

    df = cached_get_best_selling_products()

    if df.empty:
        st.info("No sales data available.")
        return

    # Sort products by delivered units sold
    chart_df = (
        df.sort_values(
            "units_sold",
            ascending=False
        )
        .reset_index(drop=True)
        .copy()
    )

    chart_df["rank"] = range(1, len(chart_df) + 1)

    first = chart_df.iloc[0]

    # Top product metrics
    cols = st.columns(3)

    cols[0].metric(
        "Top Product Units Sold",
        f"{int(first.units_sold):,}"
    )

    cols[1].metric(
        "Top Product Orders",
        f"{int(first.delivered_orders):,}"
    )

    show_brl_metric(
        cols[2],
        "Top Product Sales (BRL)",
        first.sales_amount
    )

    # Create readable product labels
    chart_df["product_label"] = chart_df.apply(
        lambda row: (
            f"No. {int(row['rank'])} | "
            f"{row['product_id'][:8]}..."
            f"{row['product_id'][-6:]}"
        ),
        axis=1
    )

    # Horizontal Top 10 chart
    st.markdown(
        "**Top 10 Products by Units Sold**"
    )

    # Leave extra room on the right for always-visible value labels.
    product_axis_max = max(
        int(chart_df["units_sold"].max()),
        1
    ) * 1.12

    product_base = alt.Chart(chart_df).encode(
        x=alt.X(
            "units_sold:Q",
            title="Delivered Units Sold",
            scale=alt.Scale(
                domain=[0, product_axis_max],
                nice=False
            ),
            axis=alt.Axis(
                format=",.0f",
                labelFontSize=12,
                titleFontSize=13
            )
        ),
        y=alt.Y(
            "product_label:N",
            title="Product Ranking",
            sort=alt.SortField(
                field="units_sold",
                order="descending"
            ),
            axis=alt.Axis(
                labelLimit=300,
                labelFontSize=12
            )
        )
    )

    product_bars = product_base.mark_bar().encode(
        tooltip=[
            alt.Tooltip(
                "rank:Q",
                title="Rank"
            ),
            alt.Tooltip(
                "product_id:N",
                title="Full Product ID"
            ),
            alt.Tooltip(
                "category:N",
                title="Category"
            ),
            alt.Tooltip(
                "units_sold:Q",
                title="Units Sold",
                format=",.0f"
            ),
            alt.Tooltip(
                "delivered_orders:Q",
                title="Delivered Orders",
                format=",.0f"
            ),
            alt.Tooltip(
                "sales_amount:Q",
                title="Sales Amount (BRL)",
                format=",.2f"
            )
        ]
    )

    # Static labels remain visible; tooltip provides additional detail on hover.
    product_labels = product_base.mark_text(
        align="left",
        baseline="middle",
        dx=6,
        fontSize=11,
        color="#334155",
        clip=False
    ).encode(
        text=alt.Text(
            "units_sold:Q",
            format=",.0f"
        )
    )

    product_chart = (
        alt.layer(product_bars, product_labels)
        .properties(height=360)
    )

    st.altair_chart(
        product_chart,
        use_container_width=True
    )

    # Ranking table
    st.markdown("**Top 10 Product Ranking**")

    display_df = format_currency_table(df)

    show_table(
        display_df,
        {
            "product_id": st.column_config.TextColumn(
                "Product ID",
                width="large"
            ),
            "category": "Category",
            "units_sold": "Units Sold",
            "delivered_orders": "Delivered Orders",
            "sales_amount": "Sales Amount (BRL)"
        }
    )

    st.caption(
        "Ranking is based on delivered units sold. "
        "Sales amount excludes freight."
    )


# ============================================================
# 8. Main Page
# ============================================================

def render_product():

    initial_state()

    st.title("Product Management")

    st.caption(
        "Manage product information, analyze categories "
        "and identify best-selling products."
    )

    # Check required files
    if not pm.DB_PATH.is_file():

        st.error(
            "Database file not found: database/olist.db"
        )
        return

    if not pm.SQL_PATH.is_file():

        st.error(
            "SQL file not found: "
            "modules/product/product_module.sql"
        )
        return

    try:

        categories = cached_get_categories()

        catalog_tab, category_tab, best_tab = st.tabs([
            "Product Catalog",
            "Category Management",
            "Best-Selling Products"
        ])

        with catalog_tab:
            render_catalog(categories)

        with category_tab:
            render_categories()

        with best_tab:
            render_best_sellers()

    except ERRORS as exc:

        st.error(
            f"Product page initialization failed: {exc}"
        )


# Run page
render_product()
