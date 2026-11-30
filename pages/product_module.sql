-- SDSC5003 | Member C: Product Management
-- Mixed candidate: original Q1/Q4; optimized Q2/Q3.
-- Benchmark against the original before replacing the application SQL.

-- Q1. Product list
-- Display product information with English category names.

SELECT
    p.product_id,
    COALESCE(
        pc.product_category_name_english,
        p.product_category_name,
        'Uncategorized'
    ) AS category,
    p.product_name_length,
    p.product_description_length,
    p.product_photos_qty,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm

FROM product AS p

LEFT JOIN product_category AS pc
    ON p.product_category_name = pc.product_category_name

ORDER BY p.product_id

LIMIT 20 OFFSET 0;

-- Q2. Product category analysis
-- Separate product counts from delivered sales aggregation.
-- This avoids counting distinct product IDs after joining every order item.
-- IS provides NULL-safe matching for products without a category value.

WITH product_counts AS (
    SELECT
        product_category_name,
        COUNT(*) AS product_count
    FROM product
    GROUP BY product_category_name
),
category_sales AS (
    SELECT
        p.product_category_name,
        COUNT(oi.order_item_id) AS units_sold,
        COUNT(DISTINCT oi.order_id) AS delivered_orders,
        ROUND(SUM(oi.price), 2) AS sales_amount
    FROM orders AS o
    JOIN order_item AS oi
        ON oi.order_id = o.order_id
    JOIN product AS p
        ON p.product_id = oi.product_id
    WHERE o.order_status = 'delivered'
    GROUP BY p.product_category_name
)
SELECT
    COALESCE(
        pc.product_category_name_english,
        c.product_category_name,
        'Uncategorized'
    ) AS category,
    c.product_count,
    COALESCE(s.units_sold, 0) AS units_sold,
    COALESCE(s.delivered_orders, 0) AS delivered_orders,
    COALESCE(s.sales_amount, 0) AS sales_amount
FROM product_counts AS c
LEFT JOIN product_category AS pc
    ON c.product_category_name = pc.product_category_name
LEFT JOIN category_sales AS s
    ON s.product_category_name IS c.product_category_name
ORDER BY
    units_sold DESC,
    sales_amount DESC;

-- Q3. Best-selling products
-- Aggregate delivered order items by product before joining descriptive tables.

WITH delivered_product_sales AS (
    SELECT
        oi.product_id,
        COUNT(oi.order_item_id) AS units_sold,
        COUNT(DISTINCT oi.order_id) AS delivered_orders,
        ROUND(SUM(oi.price), 2) AS sales_amount
    FROM orders AS o
    JOIN order_item AS oi
        ON oi.order_id = o.order_id
    WHERE o.order_status = 'delivered'
    GROUP BY oi.product_id
)
SELECT
    p.product_id,
    COALESCE(
        pc.product_category_name_english,
        p.product_category_name,
        'Uncategorized'
    ) AS category,
    s.units_sold,
    s.delivered_orders,
    s.sales_amount
FROM delivered_product_sales AS s
JOIN product AS p
    ON p.product_id = s.product_id
LEFT JOIN product_category AS pc
    ON p.product_category_name = pc.product_category_name
ORDER BY
    s.units_sold DESC,
    s.sales_amount DESC,
    p.product_id ASC
LIMIT 10;

-- Q4. Product details
-- Display product information and its historical sales performance.

SELECT
    p.product_id,

    COALESCE(
        pc.product_category_name_english,
        p.product_category_name,
        'Uncategorized'
    ) AS category,

    p.product_name_length,
    p.product_description_length,
    p.product_photos_qty,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm,

    COUNT(oi.order_item_id) AS total_order_items,

    COUNT(
        CASE
            WHEN o.order_status = 'delivered'
            THEN oi.order_item_id
        END
    ) AS delivered_units_sold,

    COUNT(
        DISTINCT CASE
            WHEN o.order_status = 'delivered'
            THEN oi.order_id
        END
    ) AS delivered_orders,

    ROUND(
        COALESCE(
            SUM(
                CASE
                    WHEN o.order_status = 'delivered'
                    THEN oi.price
                    ELSE 0
                END
            ), 0
        ), 2
    ) AS delivered_sales_amount

FROM product AS p

LEFT JOIN product_category AS pc
    ON p.product_category_name = pc.product_category_name

LEFT JOIN order_item AS oi
    ON p.product_id = oi.product_id

LEFT JOIN orders AS o
    ON oi.order_id = o.order_id

WHERE p.product_id = :product_id

GROUP BY
    p.product_id,
    p.product_category_name,
    pc.product_category_name_english,
    p.product_name_length,
    p.product_description_length,
    p.product_photos_qty,
    p.product_weight_g,
    p.product_length_cm,
    p.product_height_cm,
    p.product_width_cm;
