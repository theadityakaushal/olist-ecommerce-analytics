-- Q26: Product category sales ranking

WITH category_sales AS (

    SELECT
        p.product_category_name_english AS category,
        COUNT(*) AS items_sold,
        SUM(oi.price) AS total_sales

    FROM order_items AS oi

    INNER JOIN products AS p
        ON oi.product_id = p.product_id

    INNER JOIN orders AS o
        ON oi.order_id = o.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY p.product_category_name_english

)

SELECT
    category,
    items_sold,
    total_sales,

    RANK() OVER (
        ORDER BY total_sales DESC
    ) AS sales_rank,

    DENSE_RANK() OVER (
        ORDER BY total_sales DESC
    ) AS dense_sales_rank

FROM category_sales

ORDER BY sales_rank, category;
-- Q27: Top 3 sellers in each state

WITH seller_sales AS (

    SELECT
        s.seller_id,
        s.seller_city,
        s.seller_state,

        COUNT(DISTINCT o.order_id)
            AS total_orders,

        SUM(oi.price) AS total_sales

    FROM sellers AS s

    INNER JOIN order_items AS oi
        ON s.seller_id = oi.seller_id

    INNER JOIN orders AS o
        ON oi.order_id = o.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY
        s.seller_id,
        s.seller_city,
        s.seller_state

),

ranked_sellers AS (

    SELECT
        *,

        ROW_NUMBER() OVER (
            PARTITION BY seller_state
            ORDER BY total_sales DESC, seller_id
        ) AS seller_rank

    FROM seller_sales

)

SELECT *
FROM ranked_sellers

WHERE seller_rank <= 3

ORDER BY seller_state, seller_rank;
-- Q28: Month-over-month sales growth

WITH calendar AS (

    SELECT generate_series(
        DATE '2017-01-01',
        DATE '2018-08-01',
        INTERVAL '1 month'
    )::DATE AS order_month

),

monthly_sales AS (

    SELECT
        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS order_month,

        SUM(oi.price) AS total_sales

    FROM orders AS o

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY 1

),

sales_comparison AS (

    SELECT
        c.order_month,

        COALESCE(m.total_sales, 0)
            AS current_sales,

        LAG(
            COALESCE(m.total_sales, 0)
        ) OVER (
            ORDER BY c.order_month
        ) AS previous_month_sales

    FROM calendar AS c

    LEFT JOIN monthly_sales AS m
        ON c.order_month = m.order_month

)

SELECT
    order_month,
    current_sales,
    previous_month_sales,

    ROUND(
        current_sales - previous_month_sales,
        2
    ) AS sales_change,

    ROUND(
        100.0 *
        (current_sales - previous_month_sales)
        / NULLIF(previous_month_sales, 0),
        2
    ) AS mom_growth_percentage

FROM sales_comparison

ORDER BY order_month;
-- Q29: Cumulative merchandise sales

WITH monthly_sales AS (

    SELECT
        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS order_month,

        SUM(oi.price) AS total_sales

    FROM orders AS o

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY 1

)

SELECT
    order_month,
    total_sales,

    SUM(total_sales) OVER (

        ORDER BY order_month

        ROWS BETWEEN UNBOUNDED PRECEDING
        AND CURRENT ROW

    ) AS cumulative_sales

FROM monthly_sales

ORDER BY order_month;
-- Q30: Three-month moving average sales

WITH calendar AS (

    SELECT generate_series(
        DATE '2017-01-01',
        DATE '2018-08-01',
        INTERVAL '1 month'
    )::DATE AS order_month

),

monthly_sales AS (

    SELECT
        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS order_month,

        SUM(oi.price) AS total_sales

    FROM orders AS o

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY 1

),

sales_series AS (

    SELECT
        c.order_month,
        COALESCE(m.total_sales, 0) AS total_sales

    FROM calendar AS c

    LEFT JOIN monthly_sales AS m
        ON c.order_month = m.order_month

)

SELECT
    order_month,
    total_sales,

    CASE
        WHEN COUNT(*) OVER w = 3
        THEN ROUND(AVG(total_sales) OVER w, 2)
    END AS moving_average_3_months

FROM sales_series

WINDOW w AS (

    ORDER BY order_month

    ROWS BETWEEN 2 PRECEDING
    AND CURRENT ROW

)

ORDER BY order_month;
-- Q31: Customer Pareto analysis

WITH customer_sales AS (

    SELECT
        c.customer_unique_id,
        SUM(oi.price) AS total_spending

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY c.customer_unique_id

),

cumulative_data AS (

    SELECT
        customer_unique_id,
        total_spending,

        SUM(total_spending) OVER (
            ORDER BY total_spending DESC,
                     customer_unique_id
            ROWS BETWEEN UNBOUNDED PRECEDING
            AND CURRENT ROW
        ) AS cumulative_sales,

        SUM(total_spending) OVER ()
            AS overall_sales

    FROM customer_sales

),

pareto_data AS (

    SELECT
        *,

        CASE
            WHEN cumulative_sales - total_spending
                 < overall_sales * 0.80
            THEN 1
            ELSE 0
        END AS contributes_to_80_percent

    FROM cumulative_data

)

SELECT
    COUNT(*) AS total_customers,

    SUM(contributes_to_80_percent)
        AS customers_generating_80_percent,

    ROUND(
        100.0 * SUM(contributes_to_80_percent)
        / NULLIF(COUNT(*), 0),
        2
    ) AS customer_percentage,

    ROUND(SUM(total_spending), 2)
        AS total_sales

FROM pareto_data;
-- Q32: Product category sales contribution

WITH category_sales AS (

    SELECT
        COALESCE(
            p.product_category_name_english,
            'Unknown'
        ) AS category,

        SUM(oi.price) AS total_sales,

        COUNT(*) AS items_sold

    FROM order_items AS oi

    INNER JOIN products AS p
        ON oi.product_id = p.product_id

    INNER JOIN orders AS o
        ON oi.order_id = o.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY 1

)

SELECT
    category,
    items_sold,
    total_sales,

    ROUND(
        100.0 * total_sales /
        NULLIF(SUM(total_sales) OVER (), 0),
        2
    ) AS sales_contribution_percentage,

    ROUND(
        100.0 * SUM(total_sales) OVER (

            ORDER BY total_sales DESC, category

            ROWS BETWEEN UNBOUNDED PRECEDING
            AND CURRENT ROW

        ) / NULLIF(SUM(total_sales) OVER (), 0),
        2
    ) AS cumulative_contribution

FROM category_sales

ORDER BY total_sales DESC, category;
-- Q33: Calculate customer RFM metrics

WITH reference_date AS (

    SELECT
        MAX(order_purchase_timestamp)::DATE + 1
            AS analysis_date

    FROM orders

    WHERE order_status = 'delivered'

),

customer_rfm AS (

    SELECT
        c.customer_unique_id,

        MAX(o.order_purchase_timestamp)::DATE
            AS last_purchase_date,

        COUNT(DISTINCT o.order_id)
            AS frequency,

        SUM(oi.price)
            AS monetary

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY c.customer_unique_id

)

SELECT
    r.customer_unique_id,

    d.analysis_date - r.last_purchase_date
        AS recency,

    r.frequency,

    ROUND(r.monetary, 2) AS monetary,

    r.last_purchase_date,

    d.analysis_date

FROM customer_rfm AS r

CROSS JOIN reference_date AS d

ORDER BY monetary DESC;
-- Q34: RFM customer segmentation

WITH reference_date AS (

    SELECT
        MAX(order_purchase_timestamp)::DATE + 1
            AS analysis_date

    FROM orders

    WHERE order_status = 'delivered'

),

rfm AS (

    SELECT
        c.customer_unique_id,

        (SELECT analysis_date FROM reference_date)
            - MAX(o.order_purchase_timestamp)::DATE
            AS recency,

        COUNT(DISTINCT o.order_id)
            AS frequency,

        SUM(oi.price)
            AS monetary

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    INNER JOIN order_items AS oi
        ON o.order_id = oi.order_id

    WHERE o.order_status = 'delivered'

    GROUP BY c.customer_unique_id

),

rfm_scores AS (

    SELECT
        *,

        NTILE(5) OVER (
            ORDER BY recency DESC,
                     customer_unique_id
        ) AS r_score,

        CASE
            WHEN frequency = 1 THEN 1
            WHEN frequency = 2 THEN 3
            WHEN frequency = 3 THEN 4
            ELSE 5
        END AS f_score,

        NTILE(5) OVER (
            ORDER BY monetary ASC,
                     customer_unique_id
        ) AS m_score

    FROM rfm

),

customer_segments AS (

    SELECT
        *,

        CONCAT(r_score, f_score, m_score)
            AS rfm_score,

        CASE

            WHEN r_score >= 4
                 AND f_score >= 3
                 AND m_score >= 4
            THEN 'Champions'

            WHEN frequency > 1
                 AND r_score >= 3
            THEN 'Loyal Customers'

            WHEN frequency > 1
                 AND r_score <= 2
            THEN 'At Risk Repeat Customers'

            WHEN frequency = 1
                 AND m_score >= 4
            THEN 'High Value One-Time'

            WHEN frequency = 1
                 AND r_score >= 4
            THEN 'Recent Customers'

            WHEN r_score <= 2
            THEN 'Inactive One-Time'

            ELSE 'Other Customers'

        END AS customer_segment

    FROM rfm_scores

)

SELECT
    customer_segment,

    COUNT(*) AS total_customers,

    ROUND(AVG(recency), 2)
        AS average_recency,

    ROUND(AVG(frequency), 2)
        AS average_frequency,

    ROUND(AVG(monetary), 2)
        AS average_spending,

    ROUND(SUM(monetary), 2)
        AS total_sales

FROM customer_segments

GROUP BY customer_segment

ORDER BY total_sales DESC;
-- Q35: Customer cohort retention analysis

WITH customer_activity AS (

    SELECT DISTINCT
        c.customer_unique_id,

        DATE_TRUNC(
            'month',
            o.order_purchase_timestamp
        )::DATE AS activity_month

    FROM customers AS c

    INNER JOIN orders AS o
        ON c.customer_id = o.customer_id

    WHERE o.order_status = 'delivered'

    AND o.order_purchase_timestamp
        < DATE '2018-08-01'

),

first_purchase AS (

    SELECT
        customer_unique_id,

        MIN(activity_month) AS cohort_month

    FROM customer_activity

    GROUP BY customer_unique_id

),

cohort_sizes AS (

    SELECT
        cohort_month,
        COUNT(*) AS cohort_size

    FROM first_purchase

    WHERE cohort_month >= DATE '2017-01-01'

    GROUP BY cohort_month

),

monthly_retention AS (

    SELECT
        f.cohort_month,
        a.activity_month,

        COUNT(DISTINCT a.customer_unique_id)
            AS active_customers

    FROM first_purchase AS f

    INNER JOIN customer_activity AS a
        ON f.customer_unique_id
           = a.customer_unique_id

    GROUP BY
        f.cohort_month,
        a.activity_month

),

cohort_calendar AS (

    SELECT
        s.cohort_month,
        s.cohort_size,

        GENERATE_SERIES(
            s.cohort_month,
            DATE '2018-07-01',
            INTERVAL '1 month'
        )::DATE AS activity_month

    FROM cohort_sizes AS s

)

SELECT
    c.cohort_month,

    (
        EXTRACT(YEAR FROM c.activity_month)
        - EXTRACT(YEAR FROM c.cohort_month)
    ) * 12

    + EXTRACT(MONTH FROM c.activity_month)

    - EXTRACT(MONTH FROM c.cohort_month)

        AS month_number,

    c.cohort_size,

    COALESCE(r.active_customers, 0)
        AS active_customers,

    ROUND(
        100.0 * COALESCE(r.active_customers, 0)
        / NULLIF(c.cohort_size, 0),
        2
    ) AS retention_percentage

FROM cohort_calendar AS c

LEFT JOIN monthly_retention AS r

    ON c.cohort_month = r.cohort_month

    AND c.activity_month = r.activity_month

ORDER BY
    c.cohort_month,
    month_number;