-- Dashboard hub daily: KPI hub theo ngay
-- Grain: 1 dong / date x hub_id

CREATE OR REPLACE TABLE mart_dashboard_hub_daily AS
WITH hub_shipment_agg AS (
    SELECT
        sh.delivery_hub_id AS hub_id,
        sh.shipment_id,
        sh.final_outcome,
        sh.is_sla_breached,
        sh.hub_load_ratio_at_dispatch,
        COALESCE(
            he_first.event_date,
            sh.shipment_date
        ) AS date_key,
        CASE
            WHEN sh.delivery_hub_in_time IS NOT NULL AND sh.first_out_for_delivery_time IS NOT NULL
            THEN EXTRACT(EPOCH FROM (sh.first_out_for_delivery_time - sh.delivery_hub_in_time)) / 3600.0
        END AS dispatch_delay_hours,
        sh.delivery_hub_in_time
    FROM stg_shipments sh
    LEFT JOIN (
        SELECT shipment_id, MIN(event_date) AS event_date
        FROM stg_events
        WHERE event_code = 'ARRIVED_DELIVERY_HUB'
        GROUP BY shipment_id
    ) he_first ON sh.shipment_id = he_first.shipment_id
    WHERE sh.delivery_hub_id IS NOT NULL
      AND COALESCE(he_first.event_date, sh.shipment_date) IS NOT NULL
),
backlog_bucketed AS (
    SELECT
        date_key,
        hub_id,
        COUNT(*) FILTER (
            WHERE final_outcome NOT IN ('delivered', 'rts', 'cancelled')
        ) AS backlog_end_of_day,
        AVG(
            CASE
                WHEN final_outcome NOT IN ('delivered', 'rts', 'cancelled')
                     AND delivery_hub_in_time IS NOT NULL
                THEN EXTRACT(EPOCH FROM (
                    CAST(date_key + INTERVAL '1 day' AS TIMESTAMP) - delivery_hub_in_time
                )) / 3600.0
            END
        )::DOUBLE AS backlog_aging_avg_hours
    FROM hub_shipment_agg
    GROUP BY 1, 2
)
SELECT
    hsa.date_key,
    hsa.hub_id,
    COUNT(*) AS inbound_shipments,
    SUM(CASE WHEN hsa.final_outcome IN ('delivered', 'rts') THEN 1 ELSE 0 END)
        AS outbound_shipments,
    SUM(CASE WHEN hsa.final_outcome = 'delivered' THEN 1 ELSE 0 END) AS delivered_shipments,
    SUM(
        CASE
            WHEN hsa.final_outcome = 'delivered' AND hsa.is_sla_breached THEN 1
            ELSE 0
        END
    ) AS sla_breached_shipments,
    AVG(hsa.hub_load_ratio_at_dispatch)::DOUBLE AS hub_load_ratio_avg,
    AVG(hsa.dispatch_delay_hours)::DOUBLE AS avg_dispatch_delay_hours,
    COALESCE(bb.backlog_end_of_day, 0) AS backlog_end_of_day,
    bb.backlog_aging_avg_hours,
    SUM(
        CASE
            WHEN hsa.final_outcome = 'delivered' AND hsa.is_sla_breached THEN 1
            ELSE 0
        END
    )::DOUBLE
        / NULLIF(SUM(CASE WHEN hsa.final_outcome = 'delivered' THEN 1 ELSE 0 END), 0)::DOUBLE
        AS sla_breach_rate
FROM hub_shipment_agg hsa
LEFT JOIN backlog_bucketed bb
    ON hsa.date_key = bb.date_key
   AND hsa.hub_id = bb.hub_id
GROUP BY
    hsa.date_key,
    hsa.hub_id,
    bb.backlog_end_of_day,
    bb.backlog_aging_avg_hours
ORDER BY hsa.date_key, hsa.hub_id;
