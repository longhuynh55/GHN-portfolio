-- Staging shipments: chuan hoa kieu du lieu, snake_case columns
-- Nguon: fct_shipments (processed)

CREATE OR REPLACE TABLE stg_shipments AS
SELECT
    shipment_id::VARCHAR          AS shipment_id,
    order_id::VARCHAR             AS order_id,
    pickup_hub_id::VARCHAR        AS pickup_hub_id,
    delivery_hub_id::VARCHAR      AS delivery_hub_id,
    assigned_driver_id::VARCHAR   AS assigned_driver_id,
    shipment_status::VARCHAR      AS shipment_status,
    final_outcome::VARCHAR        AS final_outcome,
    sla_commit_hours::INT         AS sla_commit_hours,
    pickup_time::TIMESTAMP        AS pickup_time,
    first_hub_in_time::TIMESTAMP  AS first_hub_in_time,
    delivery_hub_in_time::TIMESTAMP     AS delivery_hub_in_time,
    first_out_for_delivery_time::TIMESTAMP AS first_out_for_delivery_time,
    delivered_time::TIMESTAMP     AS delivered_time,
    returned_time::TIMESTAMP      AS returned_time,
    cancelled_time::TIMESTAMP     AS cancelled_time,
    cancellation_stage::VARCHAR   AS cancellation_stage,
    cancellation_reason_code::VARCHAR AS cancellation_reason_code,
    attempt_count::INT            AS attempt_count,
    is_first_attempt_success::BOOLEAN AS is_first_attempt_success,
    is_sla_breached::BOOLEAN      AS is_sla_breached,
    lead_time_hours::DOUBLE       AS lead_time_hours,
    hub_load_ratio_at_dispatch::DOUBLE AS hub_load_ratio_at_dispatch,
    rain_intensity_at_last_mile::VARCHAR AS rain_intensity_at_last_mile,
    shipment_date::DATE           AS shipment_date,
    retry_count::INT              AS retry_count
FROM fct_shipments;
