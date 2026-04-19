-- Staging tracking events: chuan hoa kieu du lieu, snake_case columns
-- Nguon: fct_tracking_events (processed)

CREATE OR REPLACE TABLE stg_events AS
SELECT
    event_id::VARCHAR             AS event_id,
    shipment_id::VARCHAR          AS shipment_id,
    event_time::TIMESTAMP         AS event_time,
    ingested_at::TIMESTAMP        AS ingested_at,
    event_code::VARCHAR           AS event_code,
    event_group::VARCHAR          AS event_group,
    event_desc::VARCHAR           AS event_desc,
    hub_id::VARCHAR               AS hub_id,
    driver_id::VARCHAR            AS driver_id,
    attempt_no::INT               AS attempt_no,
    failure_reason_code::VARCHAR  AS failure_reason_code,
    failure_reason_detail::VARCHAR AS failure_reason_detail,
    is_system_generated::BOOLEAN  AS is_system_generated,
    is_duplicate_injected::BOOLEAN AS is_duplicate_injected,
    source_sequence_no::INT       AS source_sequence_no,
    event_date::DATE              AS event_date
FROM fct_tracking_events;
