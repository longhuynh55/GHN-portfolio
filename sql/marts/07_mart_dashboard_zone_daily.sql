-- Dashboard zone daily: KPI last-mile theo operational zone
-- Grain: 1 dong / date x operational_zone

CREATE OR REPLACE TABLE mart_dashboard_zone_daily AS
WITH shipment_base AS (
    SELECT
        COALESCE(
            sh.first_out_for_delivery_time::DATE,
            sh.delivered_time::DATE,
            sh.returned_time::DATE,
            sh.cancelled_time::DATE
        ) AS date_key,
        o.delivery_zone AS operational_zone,
        sh.shipment_id,
        sh.final_outcome,
        sh.is_first_attempt_success,
        sh.attempt_count,
        sh.retry_count,
        sh.is_sla_breached,
        sh.lead_time_hours
    FROM stg_shipments sh
    JOIN stg_orders o ON sh.order_id = o.order_id
    WHERE sh.final_outcome IS NOT NULL
      AND COALESCE(
            sh.first_out_for_delivery_time::DATE,
            sh.delivered_time::DATE,
            sh.returned_time::DATE,
            sh.cancelled_time::DATE
          ) IS NOT NULL
),
attempt_base AS (
    SELECT
        a.attempt_date AS date_key,
        o.delivery_zone AS operational_zone,
        a.failure_reason_group,
        a.failure_reason_code,
        a.attempt_result
    FROM stg_attempts a
    JOIN stg_shipments sh ON a.shipment_id = sh.shipment_id
    JOIN stg_orders o ON sh.order_id = o.order_id
),
attempt_rollup AS (
    SELECT
        date_key,
        operational_zone,
        SUM(CASE WHEN attempt_result = 'failed' THEN 1 ELSE 0 END) AS failed_attempts,
        SUM(CASE WHEN failure_reason_group = 'customer' THEN 1 ELSE 0 END) AS customer_failure_attempts,
        SUM(CASE WHEN failure_reason_group = 'address' THEN 1 ELSE 0 END) AS address_failure_attempts,
        SUM(CASE WHEN failure_reason_group = 'external' THEN 1 ELSE 0 END) AS weather_failure_attempts
    FROM attempt_base
    GROUP BY 1, 2
)
SELECT
    sb.date_key,
    sb.operational_zone,
    COUNT(*) AS shipments_completed,
    SUM(CASE WHEN sb.final_outcome = 'delivered' THEN 1 ELSE 0 END) AS delivered_shipments,
    SUM(CASE WHEN sb.final_outcome = 'rts' THEN 1 ELSE 0 END) AS rts_shipments,
    SUM(CASE WHEN sb.final_outcome = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_shipments,
    SUM(CASE WHEN sb.final_outcome = 'delivered' AND sb.is_first_attempt_success THEN 1 ELSE 0 END)
        AS delivered_first_attempt_successes,
    SUM(
        CASE
            WHEN sb.final_outcome = 'delivered' AND sb.is_sla_breached THEN 1
            ELSE 0
        END
    ) AS sla_breached_shipments,
    SUM(CASE WHEN sb.retry_count > 0 THEN 1 ELSE 0 END) AS retry_shipments,
    AVG(CASE WHEN sb.final_outcome = 'delivered' THEN sb.attempt_count END)::DOUBLE
        AS avg_attempt_count_delivered,
    AVG(CASE WHEN sb.final_outcome = 'delivered' THEN sb.lead_time_hours END)::DOUBLE
        AS avg_lead_time_hours,
    COALESCE(ar.failed_attempts, 0) AS failed_attempts,
    COALESCE(ar.customer_failure_attempts, 0) AS customer_failure_attempts,
    COALESCE(ar.address_failure_attempts, 0) AS address_failure_attempts,
    COALESCE(ar.weather_failure_attempts, 0) AS weather_failure_attempts,
    SUM(CASE WHEN sb.final_outcome = 'delivered' AND sb.is_first_attempt_success THEN 1 ELSE 0 END)::DOUBLE
        / NULLIF(SUM(CASE WHEN sb.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
        AS first_attempt_success_rate,
    SUM(
        CASE
            WHEN sb.final_outcome = 'delivered' AND sb.is_sla_breached THEN 1
            ELSE 0
        END
    )::DOUBLE
        / NULLIF(SUM(CASE WHEN sb.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
        AS sla_breach_rate,
    SUM(CASE WHEN sb.retry_count > 0 THEN 1 ELSE 0 END)::DOUBLE
        / NULLIF(COUNT(*), 0)::DOUBLE AS retry_rate,
    COALESCE(ar.customer_failure_attempts, 0)::DOUBLE
        / NULLIF(COALESCE(ar.failed_attempts, 0), 0)::DOUBLE AS customer_failure_rate,
    COALESCE(ar.address_failure_attempts, 0)::DOUBLE
        / NULLIF(COALESCE(ar.failed_attempts, 0), 0)::DOUBLE AS address_failure_rate,
    COALESCE(ar.weather_failure_attempts, 0)::DOUBLE
        / NULLIF(COALESCE(ar.failed_attempts, 0), 0)::DOUBLE AS weather_failure_rate
FROM shipment_base sb
LEFT JOIN attempt_rollup ar
    ON sb.date_key = ar.date_key
   AND sb.operational_zone = ar.operational_zone
GROUP BY
    sb.date_key,
    sb.operational_zone,
    ar.failed_attempts,
    ar.customer_failure_attempts,
    ar.address_failure_attempts,
    ar.weather_failure_attempts
ORDER BY sb.date_key, sb.operational_zone;
