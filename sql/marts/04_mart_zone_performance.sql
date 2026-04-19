-- Mart zone performance: tong hop hieu suat giao hang theo zone va ngay
-- Grain: 1 dong / date x operational_zone
-- date_key = coalesce(first_out_for_delivery_time, delivered_time, returned_time)::DATE
-- Chi tinh shipment khong bi cancelled truoc pickup

CREATE OR REPLACE TABLE mart_zone_performance AS
WITH shipment_base AS (
    -- Lay metric cap shipment tu stg_shipments JOIN stg_orders
    SELECT
        sh.shipment_id,
        sh.final_outcome,
        sh.is_first_attempt_success,
        sh.attempt_count,
        sh.first_out_for_delivery_time,
        sh.delivered_time,
        sh.returned_time,
        o.delivery_zone   AS operational_zone,
        -- Ngay last-mile
        COALESCE(
            sh.first_out_for_delivery_time::DATE,
            sh.delivered_time::DATE,
            sh.returned_time::DATE
        ) AS ops_date
    FROM stg_shipments sh
    JOIN stg_orders o ON sh.order_id = o.order_id
    -- Loai shipment cancelled truoc pickup (khong co last-mile activity)
    WHERE sh.final_outcome != 'cancelled'
),
attempt_agg AS (
    -- Failure rates cap attempt tu stg_attempts
    SELECT
        a.shipment_id,
        SUM(CASE WHEN a.failure_reason_group = 'customer' THEN 1 ELSE 0 END) AS customer_fails,
        SUM(CASE WHEN a.failure_reason_group = 'address' THEN 1 ELSE 0 END) AS address_fails,
        SUM(CASE WHEN a.failure_reason_group = 'external' THEN 1 ELSE 0 END) AS external_fails,
        SUM(CASE WHEN a.attempt_result = 'failed' THEN 1 ELSE 0 END) AS total_fails
    FROM stg_attempts a
    GROUP BY a.shipment_id
)
SELECT
    sb.ops_date                                                AS date_key,
    sb.operational_zone,

    -- Delivered shipments (tinh theo shipment)
    COUNT(CASE WHEN sb.final_outcome = 'delivered' THEN 1 END)
                                                               AS delivered_shipments,

    -- First attempt success rate: ty le giao thanh cong lan dau
    COUNT(CASE WHEN sb.is_first_attempt_success THEN 1 END)::DOUBLE
        / NULLIF(
            COUNT(CASE WHEN sb.final_outcome = 'delivered' THEN 1 END),
            0
        )::DOUBLE                                             AS first_attempt_success_rate,

    -- Average attempt count (chi tinh delivered shipments, tu shipment-level)
    AVG(CASE
        WHEN sb.final_outcome = 'delivered'
        THEN sb.attempt_count
    END)::DOUBLE                                              AS avg_attempt_count,

    -- Customer failure rate: ty le attempts fail nhom 'customer'
    SUM(COALESCE(aa.customer_fails, 0))::DOUBLE
        / NULLIF(SUM(COALESCE(aa.total_fails, 0)), 0)::DOUBLE AS customer_failure_rate,

    -- Address failure rate: ty le attempts fail nhom 'address'
    SUM(COALESCE(aa.address_fails, 0))::DOUBLE
        / NULLIF(SUM(COALESCE(aa.total_fails, 0)), 0)::DOUBLE AS address_failure_rate,

    -- Weather failure rate: ty le attempts fail nhom 'external'
    SUM(COALESCE(aa.external_fails, 0))::DOUBLE
        / NULLIF(SUM(COALESCE(aa.total_fails, 0)), 0)::DOUBLE AS weather_failure_rate

FROM shipment_base sb
LEFT JOIN attempt_agg aa ON sb.shipment_id = aa.shipment_id
GROUP BY sb.ops_date, sb.operational_zone
ORDER BY date_key, operational_zone;
