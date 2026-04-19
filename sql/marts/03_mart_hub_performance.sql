-- Mart hub performance: tong hop hieu suat hub theo ngay
-- Grain: 1 dong / date x hub_id
-- date_key = event_date tu tracking events (hub operations date)
-- Nguon: stg_events (hub events) JOIN stg_shipments

CREATE OR REPLACE TABLE mart_hub_performance AS
WITH hub_events AS (
    SELECT
        event_date                  AS date_key,
        hub_id,
        shipment_id,
        event_code
    FROM stg_events
    WHERE event_code IN ('ARRIVED_SORT_HUB', 'DEPARTED_SORT_HUB', 'ARRIVED_DELIVERY_HUB', 'OUT_FOR_DELIVERY', 'DELIVERED', 'DELIVERY_FAILED', 'RETURN_INITIATED')
),
hub_shipment_agg AS (
    SELECT
        sh.delivery_hub_id              AS hub_id,
        sh.shipment_id,
        sh.final_outcome,
        sh.is_sla_breached,
        sh.hub_load_ratio_at_dispatch,
        -- Ngay hub operations: event ARRIVED_DELIVERY_HUB hoac shipment_date
        COALESCE(
            he_first.event_date,
            sh.shipment_date
        )                               AS ops_date,
        -- Dispatch delay
        CASE
            WHEN sh.delivery_hub_in_time IS NOT NULL AND sh.first_out_for_delivery_time IS NOT NULL
            THEN EXTRACT(EPOCH FROM (sh.first_out_for_delivery_time - sh.delivery_hub_in_time)) / 3600.0
        END                             AS dispatch_delay_hours,
        -- Hub arrival time de tinh backlog aging
        sh.delivery_hub_in_time
    FROM stg_shipments sh
    LEFT JOIN (
        SELECT shipment_id, MIN(event_date) AS event_date
        FROM stg_events
        WHERE event_code = 'ARRIVED_DELIVERY_HUB'
        GROUP BY shipment_id
    ) he_first ON sh.shipment_id = he_first.shipment_id
    WHERE sh.delivery_hub_in_time IS NOT NULL
       OR sh.final_outcome != 'cancelled'
)
SELECT
    hsa.ops_date                                               AS date_key,
    hsa.hub_id,

    -- Inbound: shipment den hub giao
    COUNT(*)                                                   AS inbound_shipments,

    -- Outbound: shipment xuat tu hub giao (di giao thanh cong hoac hoan)
    SUM(CASE WHEN hsa.final_outcome IN ('delivered', 'rts') THEN 1 ELSE 0 END)
                                                               AS outbound_shipments,

    -- Average hub load ratio
    AVG(hsa.hub_load_ratio_at_dispatch)::DOUBLE                AS hub_load_ratio_avg,

    -- Backlog cuoi ngay: shipment vao hub nhung chua xu ly xong
    SUM(CASE
        WHEN hsa.final_outcome NOT IN ('delivered', 'rts', 'cancelled') THEN 1
        ELSE 0
    END)                                                       AS backlog_end_of_day,

    -- SLA breach rate (chi tinh delivered)
    SUM(
        CASE
            WHEN hsa.final_outcome = 'delivered' AND hsa.is_sla_breached THEN 1
            ELSE 0
        END
    )::DOUBLE
        / NULLIF(SUM(CASE WHEN hsa.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
                                                               AS sla_breach_rate,

    -- Average dispatch delay (tu hub nhan den di giao)
    AVG(hsa.dispatch_delay_hours)::DOUBLE                      AS avg_dispatch_delay_hours,

    -- Backlog aging: so gio trung binh shipment nam trong hub
    AVG(CASE
        WHEN hsa.final_outcome NOT IN ('delivered', 'rts', 'cancelled')
             AND hsa.delivery_hub_in_time IS NOT NULL
        THEN EXTRACT(EPOCH FROM (
            CAST(hsa.ops_date + INTERVAL '1 day' AS TIMESTAMP) - hsa.delivery_hub_in_time
        )) / 3600.0
    END)::DOUBLE                                               AS backlog_aging_avg_hours

FROM hub_shipment_agg hsa
GROUP BY hsa.ops_date, hsa.hub_id
ORDER BY date_key, hub_id;
