-- Staging delivery attempts: chuan hoa kieu du lieu, snake_case columns
-- Nguon: fct_delivery_attempts (processed)

CREATE OR REPLACE TABLE stg_attempts AS
SELECT
    attempt_id::VARCHAR           AS attempt_id,
    shipment_id::VARCHAR          AS shipment_id,
    attempt_no::INT               AS attempt_no,
    driver_id::VARCHAR            AS driver_id,
    hub_id::VARCHAR               AS hub_id,
    attempt_start_time::TIMESTAMP AS attempt_start_time,
    attempt_end_time::TIMESTAMP   AS attempt_end_time,
    attempt_result::VARCHAR       AS attempt_result,
    failure_reason_code::VARCHAR  AS failure_reason_code,
    failure_reason_group::VARCHAR AS failure_reason_group,
    cash_collected_amount::DOUBLE AS cash_collected_amount,
    driver_load_at_attempt::INT   AS driver_load_at_attempt,
    weather_snapshot::VARCHAR     AS weather_snapshot,
    attempt_date::DATE            AS attempt_date
FROM fct_delivery_attempts;
