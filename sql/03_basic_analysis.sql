-- Q1: Display customer information

SELECT
    customer_id,
    customer_unique_id,
    customer_city,
    customer_state
FROM customers
ORDER BY customer_id
LIMIT 10;
-- Q2: Identify unique order statuses

SELECT DISTINCT order_status
FROM orders
ORDER BY order_status;
-- Q3: Retrieve canceled orders

SELECT
    order_id,
    customer_id,
    order_purchase_timestamp,
    order_status
FROM orders
WHERE order_status = 'canceled'
ORDER BY order_purchase_timestamp DESC;
-- Q4: Top 10 states by order volume

SELECT
    customer_state,
    COUNT(*) AS total_orders
FROM customers
GROUP BY customer_state
ORDER BY total_orders DESC
LIMIT 10;
-- Q5: Top 10 categories by product count

SELECT
    product_category_name_english AS category,
    COUNT(*) AS total_products
FROM products
GROUP BY product_category_name_english
ORDER BY total_products DESC
LIMIT 10;
-- Q6: Payment method analysis

SELECT
    payment_type,
    COUNT(*) AS payment_records,
    COUNT(DISTINCT order_id) AS orders_using_method,
    ROUND(SUM(payment_value), 2) AS total_payment_value
FROM payments
GROUP BY payment_type
ORDER BY payment_records DESC;
-- Q7: Customer review score distribution

SELECT
    review_score,
    COUNT(*) AS total_reviews
FROM reviews
GROUP BY review_score
ORDER BY review_score DESC;
-- Q7: Customer review score distribution

SELECT
    review_score,
    COUNT(*) AS total_reviews
FROM reviews
GROUP BY review_score
ORDER BY review_score DESC;
-- Q8: Product price statistics

SELECT
    MIN(price) AS minimum_price,
    MAX(price) AS maximum_price,
    ROUND(AVG(price), 2) AS average_item_price,
    ROUND(SUM(price), 2) AS total_item_value
FROM order_items;
-- Q9: Monthly order volume

SELECT
    TO_CHAR(
        order_purchase_timestamp,
        'YYYY-MM'
    ) AS order_month,

    COUNT(*) AS total_orders

FROM orders

GROUP BY order_month
ORDER BY order_month;
-- Q10: Identify high-demand markets

SELECT
    customer_state,
    COUNT(*) AS total_orders
FROM customers
GROUP BY customer_state
HAVING COUNT(*) > 1000
ORDER BY total_orders DESC;