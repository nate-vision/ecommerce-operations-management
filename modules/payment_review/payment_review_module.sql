-- Q1 Payment Summary
SELECT
    payment_type,
    COUNT(*) AS payment_count,
    ROUND(SUM(payment_value),2) AS total_value,
    ROUND(AVG(payment_value),2) AS avg_value
FROM payment
GROUP BY payment_type
ORDER BY total_value DESC;

-- Q2 Payment Search
SELECT
    order_id,
    payment_type,
    payment_installments,
    payment_value
FROM payment
WHERE payment_type = ?
LIMIT 100;

-- Q3 Review Statistics
SELECT
    review_score,
    COUNT(*) AS review_count
FROM review
GROUP BY review_score
ORDER BY review_score DESC;

-- Q4 Review Detail
SELECT
    r.order_id,
    r.review_score,
    r.review_comment_title,
    r.review_comment_message,
    p.payment_type,
    ROUND(SUM(p.payment_value),2) AS payment_amount
FROM review r
LEFT JOIN payment p
    ON r.order_id = p.order_id
WHERE r.order_id = ?
GROUP BY r.order_id;