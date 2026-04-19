-- Mart failure reason: tong hop nguyen nhan giao that bai theo ngay, zone, failure_reason
-- Grain: 1 dong / date x operational_zone x failure_reason_code
-- date_key = attempt_date (ngay phat sinh failure)
-- Chi tinh attempts co attempt_result = 'failed'

CREATE OR REPLACE TABLE mart_failure_reason AS
WITH failed_attempts AS (
    SELECT
        a.attempt_id,
        a.shipment_id,
        a.failure_reason_code,
        a.attempt_date,
        o.delivery_zone    AS operational_zone
    FROM stg_attempts a
    JOIN stg_shipments sh ON a.shipment_id = sh.shipment_id
    JOIN stg_orders o     ON sh.order_id = o.order_id
    WHERE a.attempt_result = 'failed'
      AND a.failure_reason_code IS NOT NULL
),
zone_day_totals AS (
    -- Tong so failed attempts moi (date_key, operational_zone)
    SELECT
        attempt_date       AS date_key,
        operational_zone,
        COUNT(*)           AS total_failed_in_zone_day
    FROM failed_attempts
    GROUP BY attempt_date, operational_zone
)
SELECT
    f.attempt_date                                           AS date_key,
    f.operational_zone,
    f.failure_reason_code,

    -- So lan fail voi ly do nay
    COUNT(*)                                                 AS failed_attempt_count,

    -- So shipment bi anh huong
    COUNT(DISTINCT f.shipment_id)                            AS affected_shipment_count,

    -- Ty le trong tong failures cua zone-day
    COUNT(*)::DOUBLE
        / NULLIF(t.total_failed_in_zone_day, 0)::DOUBLE      AS share_of_failures

FROM failed_attempts f
JOIN zone_day_totals t
    ON f.attempt_date = t.date_key
    AND f.operational_zone = t.operational_zone
GROUP BY f.attempt_date, f.operational_zone, f.failure_reason_code, t.total_failed_in_zone_day
ORDER BY date_key, operational_zone, failure_reason_code;
