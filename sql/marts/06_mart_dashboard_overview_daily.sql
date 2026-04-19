-- Dashboard overview daily: KPI tong quan an toan cho BI
-- Grain: 1 dong / date
-- Muc dich: cung cap scorecard + line chart cho Overview page

CREATE OR REPLACE TABLE mart_dashboard_overview_daily AS
WITH order_daily AS (
    SELECT
        order_date AS date_key,
        COUNT(*) AS orders_created
    FROM stg_orders
    GROUP BY order_date
),
shipment_daily AS (
    SELECT
        COALESCE(
            delivered_time::DATE,
            returned_time::DATE,
            cancelled_time::DATE
        ) AS date_key,
        COUNT(*) AS shipments_completed,
        SUM(CASE WHEN final_outcome = 'delivered' THEN 1 ELSE 0 END) AS delivered_shipments,
        SUM(
            CASE
                WHEN final_outcome = 'delivered' AND NOT is_sla_breached THEN 1
                ELSE 0
            END
        ) AS on_time_deliveries,
        SUM(
            CASE
                WHEN final_outcome = 'delivered' AND is_sla_breached THEN 1
                ELSE 0
            END
        ) AS sla_breached_shipments,
        SUM(CASE WHEN retry_count > 0 THEN 1 ELSE 0 END) AS retry_shipments,
        SUM(CASE WHEN final_outcome = 'rts' THEN 1 ELSE 0 END) AS rts_shipments,
        SUM(CASE WHEN final_outcome = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_shipments,
        AVG(CASE WHEN final_outcome = 'delivered' THEN lead_time_hours END)::DOUBLE
            AS avg_lead_time_hours
    FROM stg_shipments
    WHERE final_outcome IS NOT NULL
    GROUP BY 1
)
SELECT
    COALESCE(o.date_key, s.date_key) AS date_key,
    COALESCE(o.orders_created, 0) AS orders_created,
    COALESCE(s.shipments_completed, 0) AS shipments_completed,
    COALESCE(s.delivered_shipments, 0) AS delivered_shipments,
    COALESCE(s.on_time_deliveries, 0) AS on_time_deliveries,
    COALESCE(s.sla_breached_shipments, 0) AS sla_breached_shipments,
    COALESCE(s.retry_shipments, 0) AS retry_shipments,
    COALESCE(s.rts_shipments, 0) AS rts_shipments,
    COALESCE(s.cancelled_shipments, 0) AS cancelled_shipments,
    s.avg_lead_time_hours,
    COALESCE(s.on_time_deliveries, 0)::DOUBLE
        / NULLIF(COALESCE(s.delivered_shipments, 0), 0)::DOUBLE AS on_time_delivery_rate,
    COALESCE(s.sla_breached_shipments, 0)::DOUBLE
        / NULLIF(COALESCE(s.delivered_shipments, 0), 0)::DOUBLE AS sla_breach_rate,
    COALESCE(s.retry_shipments, 0)::DOUBLE
        / NULLIF(COALESCE(s.shipments_completed, 0), 0)::DOUBLE AS retry_rate,
    COALESCE(s.rts_shipments, 0)::DOUBLE
        / NULLIF(COALESCE(s.shipments_completed, 0), 0)::DOUBLE AS rts_rate,
    COALESCE(s.cancelled_shipments, 0)::DOUBLE
        / NULLIF(COALESCE(s.shipments_completed, 0), 0)::DOUBLE AS cancelled_rate
FROM order_daily o
FULL OUTER JOIN shipment_daily s
    ON o.date_key = s.date_key
ORDER BY date_key;
