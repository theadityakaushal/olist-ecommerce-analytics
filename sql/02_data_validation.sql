
-- ==========================================
-- DATABASE VALIDATION
-- Query 1: Verify table record counts
-- ==========================================

SELECT 'customers' AS table_name,
       COUNT(*) AS total_records
FROM customers

UNION ALL

SELECT 'orders', COUNT(*)
FROM orders

UNION ALL

SELECT 'order_items', COUNT(*)
FROM order_items

UNION ALL

SELECT 'payments', COUNT(*)
FROM payments

UNION ALL

SELECT 'reviews', COUNT(*)
FROM reviews

UNION ALL

SELECT 'products', COUNT(*)
FROM products

UNION ALL

SELECT 'sellers', COUNT(*)
FROM sellers

UNION ALL

SELECT 'geolocation', COUNT(*)
FROM geolocation

UNION ALL

SELECT 'category_translation', COUNT(*)
FROM category_translation;

-- Query 2: Validate order KPIs

SELECT
    COUNT(*) AS total_orders,

    COUNT(
        CASE
            WHEN order_status = 'delivered'
            THEN 1
        END
    ) AS delivered_orders,

    COUNT(
        CASE
            WHEN order_status = 'canceled'
            THEN 1
        END
    ) AS canceled_orders,

    ROUND(
        100.0 * COUNT(
            CASE
                WHEN order_status = 'delivered'
                THEN 1
            END
        ) / COUNT(*), 2
    ) AS delivery_success_rate,

    ROUND(
        100.0 * COUNT(
            CASE
                WHEN order_status = 'canceled'
                THEN 1
            END
        ) / COUNT(*), 2
    ) AS cancellation_rate

FROM orders;

-- Query 3: Validate merchandise sales

SELECT
    SUM(oi.price) AS total_merchandise_sales,

    COUNT(DISTINCT o.order_id)
        AS delivered_orders_with_items,

    ROUND(
        SUM(oi.price) /
        NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    ) AS average_order_value

FROM orders AS o

INNER JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE o.order_status = 'delivered';



-- Query 4: Validate delivery performance

SELECT

    COUNT(*) AS evaluated_deliveries,

    COUNT(
        CASE
            WHEN order_delivered_customer_date::DATE
                 <= order_estimated_delivery_date::DATE
            THEN 1
        END
    ) AS on_time_deliveries,

    COUNT(
        CASE
            WHEN order_delivered_customer_date::DATE
                 > order_estimated_delivery_date::DATE
            THEN 1
        END
    ) AS late_deliveries,

    ROUND(
        100.0 * COUNT(
            CASE
                WHEN order_delivered_customer_date::DATE
                     <= order_estimated_delivery_date::DATE
                THEN 1
            END
        ) / COUNT(*), 2
    ) AS on_time_delivery_rate

FROM orders

WHERE order_status = 'delivered'
AND order_delivered_customer_date IS NOT NULL
AND order_estimated_delivery_date IS NOT NULL;


