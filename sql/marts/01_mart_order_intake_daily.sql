-- Mart order intake daily: tong hop don hang moi theo ngay, zone, seller_segment
-- Grain: 1 dong / order_date x operational_zone x seller_segment
-- date_key = order_created_at::DATE (tuong duong order_date)
-- Nguon: stg_orders JOIN dim_seller

CREATE OR REPLACE TABLE mart_order_intake_daily AS
SELECT
    o.order_date                                          AS date_key,
    o.delivery_zone                                       AS operational_zone,
    s.seller_segment                                      AS seller_segment,
    COUNT(*)                                              AS orders_created,
    -- Ty le COD: don COD tren tong don (dung payment_type)
    AVG(CASE WHEN o.payment_type = 'COD' THEN 1.0 ELSE 0.0 END)::DOUBLE
                                                           AS cod_share,
    AVG(o.declared_value)::DOUBLE                          AS avg_declared_value,
    AVG(o.address_quality_score)::DOUBLE                   AS avg_address_quality_score
FROM stg_orders o
JOIN dim_seller s ON o.seller_id = s.seller_id
GROUP BY o.order_date, o.delivery_zone, s.seller_segment
ORDER BY date_key, operational_zone, seller_segment;
