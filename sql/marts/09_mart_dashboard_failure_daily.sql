-- Dashboard failure daily: phan bo ly do fail theo ngay va zone
-- Grain: 1 dong / date x operational_zone x failure_reason_code

CREATE OR REPLACE TABLE mart_dashboard_failure_daily AS
WITH failed_attempts AS (
    SELECT
        a.attempt_date AS date_key,
        o.delivery_zone AS operational_zone,
        a.failure_reason_code,
        a.shipment_id
    FROM stg_attempts a
    JOIN stg_shipments sh ON a.shipment_id = sh.shipment_id
    JOIN stg_orders o ON sh.order_id = o.order_id
    WHERE a.attempt_result = 'failed'
      AND a.failure_reason_code IS NOT NULL
),
zone_day_totals AS (
    SELECT
        date_key,
        operational_zone,
        COUNT(*) AS total_failed_attempts
    FROM failed_attempts
    GROUP BY 1, 2
)
SELECT
    fa.date_key,
    fa.operational_zone,
    fa.failure_reason_code,
    COUNT(*) AS failed_attempt_count,
    COUNT(DISTINCT fa.shipment_id) AS affected_shipment_count,
    zdt.total_failed_attempts,
    COUNT(*)::DOUBLE / NULLIF(zdt.total_failed_attempts, 0)::DOUBLE AS share_of_failures
FROM failed_attempts fa
JOIN zone_day_totals zdt
  ON fa.date_key = zdt.date_key
 AND fa.operational_zone = zdt.operational_zone
GROUP BY
    fa.date_key,
    fa.operational_zone,
    fa.failure_reason_code,
    zdt.total_failed_attempts
ORDER BY fa.date_key, fa.operational_zone, fa.failure_reason_code;
