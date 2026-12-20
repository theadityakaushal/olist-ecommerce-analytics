-- Q11: Top 10 product categories by sales

SELECT
    p.product_category_name_english AS category,
    COUNT(oi.order_item_id) AS items_sold,
    COUNT(DISTINCT o.order_id) AS total_orders,
    ROUND(SUM(oi.price), 2) AS total_sales

FROM order_items AS oi

INNER JOIN products AS p
    ON oi.product_id = p.product_id

INNER JOIN orders AS o
    ON oi.order_id = o.order_id

WHERE o.order_status = 'delivered'

GROUP BY p.product_category_name_english

ORDER BY total_sales DESC

LIMIT 10;
-- Q12: Top 10 sellers by sales

SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(oi.order_item_id) AS items_sold,
    ROUND(SUM(oi.price), 2) AS total_sales

FROM order_items AS oi

INNER JOIN sellers AS s
    ON oi.seller_id = s.seller_id

INNER JOIN orders AS o
    ON oi.order_id = o.order_id

WHERE o.order_status = 'delivered'

GROUP BY
    s.seller_id,
    s.seller_city,
    s.seller_state

ORDER BY total_sales DESC

LIMIT 10;
-- Q13: State-wise sales analysis

SELECT
    c.customer_state,
    COUNT(DISTINCT o.order_id) AS delivered_orders,
    COUNT(oi.order_item_id) AS items_sold,
    ROUND(SUM(oi.price), 2) AS total_sales,
    ROUND(
        SUM(oi.price) /
        NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    ) AS average_order_value

FROM orders AS o

INNER JOIN customers AS c
    ON o.customer_id = c.customer_id

INNER JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE o.order_status = 'delivered'

GROUP BY c.customer_state

ORDER BY total_sales DESC;
-- Q14: Identify repeat customers

SELECT
    c.customer_unique_id,
    COUNT(DISTINCT o.order_id) AS total_orders

FROM customers AS c

INNER JOIN orders AS o
    ON c.customer_id = o.customer_id

WHERE o.order_status = 'delivered'

GROUP BY c.customer_unique_id

HAVING COUNT(DISTINCT o.order_id) > 1

ORDER BY total_orders DESC

LIMIT 20;
-- Q14A: Repeat customer rate

SELECT
    COUNT(*) AS purchasing_customers,

    COUNT(
        CASE WHEN total_orders > 1 THEN 1 END
    ) AS repeat_customers,

    COUNT(
        CASE WHEN total_orders = 1 THEN 1 END
    ) AS one_time_customers,

    ROUND(
        100.0 * COUNT(
            CASE WHEN total_orders > 1 THEN 1 END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS repeat_customer_rate

FROM (

    SELECT
        c.customer_unique_id,
        COUNT(DISTINCT o.order_id) AS total_orders

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    WHERE o.order_status = 'delivered'

    GROUP BY c.customer_unique_id

) AS customer_orders;
-- Q15: Delivery performance vs review scores

SELECT
    CASE
        WHEN o.order_delivered_customer_date::DATE
             <= o.order_estimated_delivery_date::DATE
        THEN 'On Time'
        ELSE 'Late'
    END AS delivery_performance,

    COUNT(*) AS reviewed_orders,

    ROUND(
        AVG(r.average_review_score), 2
    ) AS average_rating

FROM orders AS o

INNER JOIN (

    SELECT
        order_id,
        AVG(review_score) AS average_review_score
    FROM reviews
    GROUP BY order_id

) AS r
    ON o.order_id = r.order_id

WHERE o.order_status = 'delivered'

AND o.order_delivered_customer_date IS NOT NULL

AND o.order_estimated_delivery_date IS NOT NULL

GROUP BY delivery_performance

ORDER BY average_rating DESC;
-- Q16: Top 10 customers by spending

SELECT
    c.customer_unique_id,
    COUNT(DISTINCT o.order_id) AS total_orders,
    COUNT(*) AS total_items,
    ROUND(SUM(oi.price), 2) AS total_spending

FROM customers AS c

INNER JOIN orders AS o
    ON c.customer_id = o.customer_id

INNER JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE o.order_status = 'delivered'

GROUP BY c.customer_unique_id

ORDER BY total_spending DESC

LIMIT 10;
-- Q17: Installment payment analysis

SELECT
    p.payment_installments,

    COUNT(*) AS payment_records,

    COUNT(DISTINCT p.order_id) AS total_orders,

    ROUND(AVG(p.payment_value), 2)
        AS average_payment,

    ROUND(SUM(p.payment_value), 2)
        AS total_payment_value

FROM payments AS p

INNER JOIN orders AS o
    ON p.order_id = o.order_id

WHERE o.order_status = 'delivered'
AND p.payment_type = 'credit_card'
AND p.payment_installments > 0

GROUP BY p.payment_installments

ORDER BY payment_installments;
-- Q18: Order value segmentation

SELECT
    CASE
        WHEN order_value < 100 THEN 'Budget'
        WHEN order_value < 300 THEN 'Standard'
        WHEN order_value < 500 THEN 'Premium'
        ELSE 'High Value'
    END AS order_segment,

    COUNT(*) AS total_orders,

    ROUND(AVG(order_value), 2)
        AS average_order_value,

    ROUND(SUM(order_value), 2)
        AS total_sales

FROM (

    SELECT
        o.order_id,
        SUM(oi.price) AS order_value

    FROM orders AS o

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY o.order_id

) AS order_summary

GROUP BY order_segment

ORDER BY total_sales DESC;
-- Q19A: Orders without order items

SELECT
    o.order_status,
    COUNT(*) AS orders_without_items

FROM orders AS o

LEFT JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE oi.order_id IS NULL

GROUP BY o.order_status

ORDER BY orders_without_items DESC;
-- Q19B: Orders without payments

SELECT
    o.order_id,
    o.order_status,
    o.order_purchase_timestamp

FROM orders AS o

LEFT JOIN payments AS p
    ON o.order_id = p.order_id

WHERE p.order_id IS NULL;
-- Q20: State-wise freight analysis

SELECT
    c.customer_state,

    COUNT(DISTINCT o.order_id)
        AS total_delivered_orders,

    ROUND(SUM(oi.price), 2)
        AS merchandise_sales,

    ROUND(SUM(oi.freight_value), 2)
        AS total_freight,

    ROUND(
        SUM(oi.freight_value) /
        NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    ) AS average_freight_per_order,

    ROUND(
        100.0 * SUM(oi.freight_value) /
        NULLIF(SUM(oi.price), 0),
        2
    ) AS freight_to_sales_percentage

FROM orders AS o

INNER JOIN customers AS c
    ON o.customer_id = c.customer_id

INNER JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE o.order_status = 'delivered'

GROUP BY c.customer_state

ORDER BY average_freight_per_order DESC;
-- Q21: Regional logistics performance

SELECT
    c.customer_state,

    COUNT(*) AS evaluated_deliveries,

    ROUND(
        AVG(
            EXTRACT(EPOCH FROM (
                o.order_delivered_customer_date
                - o.order_purchase_timestamp
            )) / 86400
        ), 2
    ) AS average_delivery_days,

    COUNT(
        CASE
            WHEN o.order_delivered_customer_date::DATE
                 > o.order_estimated_delivery_date::DATE
            THEN 1
        END
    ) AS late_deliveries,

    ROUND(
        100.0 * COUNT(
            CASE
                WHEN o.order_delivered_customer_date::DATE
                     > o.order_estimated_delivery_date::DATE
                THEN 1
            END
        ) / NULLIF(COUNT(*), 0),
        2
    ) AS late_delivery_rate

FROM orders AS o

INNER JOIN customers AS c
    ON o.customer_id = c.customer_id

WHERE o.order_status = 'delivered'
AND o.order_delivered_customer_date IS NOT NULL
AND o.order_estimated_delivery_date IS NOT NULL
AND o.order_purchase_timestamp IS NOT NULL
AND o.order_delivered_customer_date
    >= o.order_purchase_timestamp

GROUP BY c.customer_state

ORDER BY late_delivery_rate DESC;
-- Q22: Monthly sales performance

SELECT
    TO_CHAR(
        o.order_purchase_timestamp,
        'YYYY-MM'
    ) AS order_month,

    COUNT(DISTINCT o.order_id)
        AS delivered_orders,

    COUNT(*) AS items_sold,

    ROUND(SUM(oi.price), 2)
        AS monthly_sales,

    ROUND(
        SUM(oi.price) /
        NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    ) AS average_order_value

FROM orders AS o

INNER JOIN order_items AS oi
    ON o.order_id = oi.order_id

WHERE o.order_status = 'delivered'

GROUP BY order_month

ORDER BY order_month;
-- Q23: Customer purchase frequency

SELECT
    purchase_frequency,

    COUNT(*) AS total_customers,

    SUM(purchase_frequency)
        AS total_delivered_orders

FROM (

    SELECT
        c.customer_unique_id,

        COUNT(DISTINCT o.order_id)
            AS purchase_frequency

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    WHERE o.order_status = 'delivered'

    GROUP BY c.customer_unique_id

) AS customer_frequency

GROUP BY purchase_frequency

ORDER BY purchase_frequency;
-- Q24: Seller delivery performance

SELECT
    s.seller_id,
    s.seller_city,
    s.seller_state,

    COUNT(DISTINCT o.order_id)
        AS evaluated_orders,

    COUNT(DISTINCT CASE
        WHEN o.order_delivered_customer_date::DATE
             > o.order_estimated_delivery_date::DATE
        THEN o.order_id
    END) AS late_orders,

    ROUND(
        100.0 * COUNT(DISTINCT CASE
            WHEN o.order_delivered_customer_date::DATE
                 > o.order_estimated_delivery_date::DATE
            THEN o.order_id
        END) /
        NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    ) AS late_delivery_rate

FROM sellers AS s

INNER JOIN order_items AS oi
    ON s.seller_id = oi.seller_id

INNER JOIN orders AS o
    ON oi.order_id = o.order_id

WHERE o.order_status = 'delivered'
AND o.order_delivered_customer_date IS NOT NULL
AND o.order_estimated_delivery_date IS NOT NULL

GROUP BY
    s.seller_id,
    s.seller_city,
    s.seller_state

HAVING COUNT(DISTINCT o.order_id) >= 100

ORDER BY late_delivery_rate DESC

LIMIT 10;
-- Q25: Comparable-period sales growth

SELECT
    sales_2017,
    sales_2018,

    ROUND(
        sales_2018 - sales_2017,
        2
    ) AS absolute_sales_growth,

    ROUND(
        100.0 * (sales_2018 - sales_2017) /
        NULLIF(sales_2017, 0),
        2
    ) AS yoy_growth_percentage

FROM (

    SELECT

        SUM(
            CASE
                WHEN EXTRACT(
                    YEAR FROM o.order_purchase_timestamp
                ) = 2017
                THEN oi.price
                ELSE 0
            END
        ) AS sales_2017,

        SUM(
            CASE
                WHEN EXTRACT(
                    YEAR FROM o.order_purchase_timestamp
                ) = 2018
                THEN oi.price
                ELSE 0
            END
        ) AS sales_2018

    FROM orders AS o

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    AND EXTRACT(
        YEAR FROM o.order_purchase_timestamp
    ) IN (2017, 2018)

    AND EXTRACT(
        MONTH FROM o.order_purchase_timestamp
    ) BETWEEN 1 AND 8

) AS yearly_comparison;