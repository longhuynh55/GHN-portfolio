-- Staging orders: chuan hoa kieu du lieu, snake_case columns
-- Nguon: fct_orders (processed)

CREATE OR REPLACE TABLE stg_orders AS
SELECT
    order_id::VARCHAR             AS order_id,
    seller_id::VARCHAR            AS seller_id,
    order_created_at::TIMESTAMP   AS order_created_at,
    promised_delivery_date::DATE  AS promised_delivery_date,
    service_type::VARCHAR         AS service_type,
    payment_type::VARCHAR         AS payment_type,
    cod_amount::DOUBLE            AS cod_amount,
    declared_value::DOUBLE        AS declared_value,
    weight_gram::BIGINT           AS weight_gram,
    parcel_size::VARCHAR          AS parcel_size,
    is_fragile::BOOLEAN           AS is_fragile,
    delivery_location_id::VARCHAR AS delivery_location_id,
    delivery_zone::VARCHAR        AS delivery_zone,
    address_type::VARCHAR         AS address_type,
    address_quality_score::DOUBLE AS address_quality_score,
    hem_score::BIGINT             AS hem_score,
    building_restriction_flag::BOOLEAN AS building_restriction_flag,
    customer_available_window::VARCHAR AS customer_available_window,
    order_date::DATE              AS order_date
FROM fct_orders;
