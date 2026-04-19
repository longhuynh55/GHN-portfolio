-- =============================================================================
-- QA: Data Quality Checks
-- Moi assertion la mot SELECT tra ve dong CHI KHI co loi (0 dong = pass).
-- Tat ca duoc noi bang UNION ALL de runner thu thap mot tap ket qua duy nhat.
-- Tham chieu: docs/generation-rules.md muc 12
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. orders_shipments_count_match
-- So dong fct_orders phai bang so dong fct_shipments (1 order = 1 shipment)
-- -----------------------------------------------------------------------------
SELECT 'orders_shipments_count_match' AS check_name,
       'N/A' AS id_example,
       'order_count=' || CAST(o_cnt AS VARCHAR) || ', shipment_count=' || CAST(s_cnt AS VARCHAR) AS detail
FROM (SELECT COUNT(*) AS o_cnt FROM fct_orders),
     (SELECT COUNT(*) AS s_cnt FROM fct_shipments)
WHERE o_cnt != s_cnt


UNION ALL


-- -----------------------------------------------------------------------------
-- 2. all_shipments_have_order_created
-- Moi shipment phai co it nhat 1 event ORDER_CREATED
-- -----------------------------------------------------------------------------
SELECT 'all_shipments_have_order_created' AS check_name,
       s.shipment_id AS id_example,
       'Thieu event ORDER_CREATED' AS detail
FROM fct_shipments s
LEFT JOIN (
    SELECT shipment_id
    FROM fct_tracking_events
    WHERE event_code = 'ORDER_CREATED'
    GROUP BY shipment_id
) oc ON s.shipment_id = oc.shipment_id
WHERE oc.shipment_id IS NULL


UNION ALL


-- -----------------------------------------------------------------------------
-- 3. delivered_have_delivered_event
-- Shipment co final_outcome = 'delivered' phai co it nhat 1 event DELIVERED
-- -----------------------------------------------------------------------------
SELECT 'delivered_have_delivered_event' AS check_name,
       s.shipment_id AS id_example,
       'final_outcome=delivered nhung thua event DELIVERED' AS detail
FROM fct_shipments s
LEFT JOIN (
    SELECT shipment_id
    FROM fct_tracking_events
    WHERE event_code = 'DELIVERED'
    GROUP BY shipment_id
) d ON s.shipment_id = d.shipment_id
WHERE s.final_outcome = 'delivered'
  AND d.shipment_id IS NULL


UNION ALL


-- -----------------------------------------------------------------------------
-- 4. rts_have_return_initiated
-- Shipment co final_outcome = 'rts' phai co event RETURN_INITIATED
-- -----------------------------------------------------------------------------
SELECT 'rts_have_return_initiated' AS check_name,
       s.shipment_id AS id_example,
       'final_outcome=rts nhung thua event RETURN_INITIATED' AS detail
FROM fct_shipments s
LEFT JOIN (
    SELECT shipment_id
    FROM fct_tracking_events
    WHERE event_code = 'RETURN_INITIATED'
    GROUP BY shipment_id
) ri ON s.shipment_id = ri.shipment_id
WHERE s.final_outcome = 'rts'
  AND ri.shipment_id IS NULL


UNION ALL


-- -----------------------------------------------------------------------------
-- 5. cancelled_have_cancel_event
-- Shipment co final_outcome = 'cancelled' phai co it nhat 1 event
-- CANCELLED_BY_CUSTOMER, CANCELLED_BY_SELLER, hoac CANCELLED_IN_TRANSIT
-- -----------------------------------------------------------------------------
SELECT 'cancelled_have_cancel_event' AS check_name,
       s.shipment_id AS id_example,
       'final_outcome=cancelled nhung thua event cancel' AS detail
FROM fct_shipments s
LEFT JOIN (
    SELECT shipment_id
    FROM fct_tracking_events
    WHERE event_code IN ('CANCELLED_BY_CUSTOMER', 'CANCELLED_BY_SELLER', 'CANCELLED_IN_TRANSIT')
    GROUP BY shipment_id
) ce ON s.shipment_id = ce.shipment_id
WHERE s.final_outcome = 'cancelled'
  AND ce.shipment_id IS NULL


UNION ALL


-- -----------------------------------------------------------------------------
-- 6. attempt_count_consistent
-- Cot attempt_count trong fct_shipments phai khop voi so dong thuc te
-- trong fct_delivery_attempts
-- -----------------------------------------------------------------------------
SELECT 'attempt_count_consistent' AS check_name,
       s.shipment_id AS id_example,
       'attempt_count=' || CAST(s.attempt_count AS VARCHAR) ||
       ', thuc te=' || CAST(COALESCE(a.actual_cnt, 0) AS VARCHAR) AS detail
FROM fct_shipments s
LEFT JOIN (
    SELECT shipment_id, COUNT(*) AS actual_cnt
    FROM fct_delivery_attempts
    GROUP BY shipment_id
) a ON s.shipment_id = a.shipment_id
WHERE s.attempt_count != COALESCE(a.actual_cnt, 0)


UNION ALL


-- -----------------------------------------------------------------------------
-- 7. delivered_time_after_first_ofd
-- delivered_time khong duoc nho hon first_out_for_delivery_time
-- (chi kiem tra shipment co ca hai gia tri khac NULL)
-- -----------------------------------------------------------------------------
SELECT 'delivered_time_after_first_ofd' AS check_name,
       s.shipment_id AS id_example,
       'delivered_time truoc first_out_for_delivery_time' AS detail
FROM fct_shipments s
WHERE s.delivered_time IS NOT NULL
  AND s.first_out_for_delivery_time IS NOT NULL
  AND s.delivered_time < s.first_out_for_delivery_time


UNION ALL


-- -----------------------------------------------------------------------------
-- 8. first_attempt_success_consistent
-- is_first_attempt_success = true chi hop le khi attempt_count = 1
-- VA final_outcome = 'delivered'
-- -----------------------------------------------------------------------------
SELECT 'first_attempt_success_consistent' AS check_name,
       s.shipment_id AS id_example,
       'is_first_attempt_success=true nhung attempt_count=' || CAST(s.attempt_count AS VARCHAR) ||
       ', final_outcome=' || COALESCE(s.final_outcome, 'NULL') AS detail
FROM fct_shipments s
WHERE s.is_first_attempt_success = true
  AND (s.attempt_count != 1 OR s.final_outcome != 'delivered')


UNION ALL


-- -----------------------------------------------------------------------------
-- 9. no_negative_lead_time
-- lead_time_hours phai duong cho moi gia tri khac NULL
-- (lead_time_hours <= 0 la bat hop le vi tu tao don den ket qua phai > 0)
-- -----------------------------------------------------------------------------
SELECT 'no_negative_lead_time' AS check_name,
       s.shipment_id AS id_example,
       'lead_time_hours=' || CAST(s.lead_time_hours AS VARCHAR) AS detail
FROM fct_shipments s
WHERE s.lead_time_hours IS NOT NULL
  AND s.lead_time_hours <= 0


UNION ALL


-- -----------------------------------------------------------------------------
-- 10. event_time_ordering
-- Events trong cung shipment phai co event_time tang dan theo source_sequence_no.
-- Tim cac cap event lien tiep ma event sau co thoi gian nho hon hoac bang event truoc.
-- Loai bo cac event duoc danh dau la duplicate (is_duplicate_injected = true).
-- -----------------------------------------------------------------------------
SELECT 'event_time_ordering' AS check_name,
       cur.shipment_id AS id_example,
       'seq ' || CAST(prev.source_sequence_no AS VARCHAR) ||
       ' (' || CAST(prev.event_time AS VARCHAR) || ') -> ' ||
       'seq ' || CAST(cur.source_sequence_no AS VARCHAR) ||
       ' (' || CAST(cur.event_time AS VARCHAR) || ')' AS detail
FROM fct_tracking_events cur
JOIN fct_tracking_events prev
  ON cur.shipment_id = prev.shipment_id
 AND cur.source_sequence_no = prev.source_sequence_no + 1
 AND cur.is_duplicate_injected = false
 AND prev.is_duplicate_injected = false
WHERE cur.event_time < prev.event_time;
