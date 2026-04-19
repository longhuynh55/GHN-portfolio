-- Mart ops daily: tong hop KPI van hanh giao hang theo ngay, zone, service_type
-- Grain: 1 dong / date x operational_zone x service_type
-- date_key = coalesce(delivered_time, returned_time, cancelled_time)::DATE
-- Chi tinh shipment da co final_outcome
-- Nguon: stg_shipments JOIN stg_orders

CREATE OR REPLACE TABLE mart_ops_daily AS
WITH shipments_with_zone AS (
    SELECT
        sh.*,
        o.delivery_zone,
        o.service_type
    FROM stg_shipments sh
    JOIN stg_orders o ON sh.order_id = o.order_id
    WHERE sh.final_outcome IS NOT NULL
),
outcome_base AS (
    SELECT
        *,
        -- Ngay ket qua: uu tien delivered, returned, cancelled
        COALESCE(
            delivered_time::DATE,
            returned_time::DATE,
            cancelled_time::DATE
        ) AS outcome_date
    FROM shipments_with_zone
),
shipments_created_sub AS (
    -- Dem shipment tao ngay ngay outcome (shipment_date = outcome_date)
    SELECT delivery_zone, service_type, shipment_date AS date_key, COUNT(*) AS cnt
    FROM shipments_with_zone
    GROUP BY delivery_zone, service_type, shipment_date
)
SELECT
    ob.outcome_date                                          AS date_key,
    ob.delivery_zone                                         AS operational_zone,
    ob.service_type                                          AS service_type,

    -- Shipments created theo shipment_date = date_key (join tu sub)
    SUM(COALESCE(sc.cnt, 0))                                AS shipments_created,

    -- Shipments completed: da co ket qua cuoi
    COUNT(*)                                                 AS shipments_completed,

    -- On-time delivery rate: giao thanh cong va khong vi pham SLA
    SUM(CASE WHEN ob.final_outcome = 'delivered' AND NOT ob.is_sla_breached THEN 1 ELSE 0 END)::DOUBLE
        / NULLIF(SUM(CASE WHEN ob.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
                                                             AS on_time_delivery_rate,

    -- SLA breach rate: ty le vi pham SLA trong delivered shipments
    SUM(
        CASE
            WHEN ob.final_outcome = 'delivered' AND ob.is_sla_breached THEN 1
            ELSE 0
        END
    )::DOUBLE
        / NULLIF(SUM(CASE WHEN ob.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
                                                             AS sla_breach_rate,

    -- Average lead time (chi tinh delivered)
    AVG(CASE WHEN ob.final_outcome = 'delivered' THEN ob.lead_time_hours END)::DOUBLE
                                                             AS avg_lead_time_hours,

    -- Retry rate: ty le shipment co >= 1 retry (retry_count > 0)
    SUM(CASE WHEN ob.retry_count > 0 THEN 1 ELSE 0 END)::DOUBLE
        / NULLIF(COUNT(*), 0)::DOUBLE                        AS retry_rate,

    -- RTS rate: ty le hoan hang
    SUM(CASE WHEN ob.final_outcome = 'rts' THEN 1 ELSE 0 END)::DOUBLE
        / NULLIF(COUNT(*), 0)::DOUBLE                        AS rts_rate

FROM outcome_base ob
LEFT JOIN shipments_created_sub sc
    ON ob.delivery_zone = sc.delivery_zone
    AND ob.service_type = sc.service_type
    AND ob.outcome_date = sc.date_key
GROUP BY ob.outcome_date, ob.delivery_zone, ob.service_type
ORDER BY date_key, operational_zone, service_type;
