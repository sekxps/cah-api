WITH params AS (
    SELECT CAST(:start_date AS DATE) AS date_from,
           DATE_ADD(CAST(:end_date AS DATE), INTERVAL 1 DAY) AS date_until,
           NULLIF(TRIM(:main_dep), '') AS dep
),
services AS (
    SELECT s.health_med_service_id AS service_id, NULLIF(TRIM(s.vn),'') AS vn,
           NULLIF(TRIM(s.hn),'') AS hn, o.pttype, o.vn AS matched_vn
    FROM health_med_service s
    CROSS JOIN params p
    LEFT JOIN ovst o ON o.vn = s.vn
    WHERE s.service_date >= p.date_from AND s.service_date < p.date_until
      AND (p.dep IS NULL OR o.main_dep = p.dep)
),
selected_ops AS (
    SELECT s.service_id, a.health_med_service_operation_id AS op_id,
           s.vn, s.hn, s.pttype, a.health_med_provider_id AS provider_id,
           a.health_med_operation_item_id AS operation_id,
           COALESCE(a.health_med_service_operation_time_minute,0) AS minutes
    FROM services s
    JOIN health_med_service_operation a ON a.health_med_service_id = s.service_id
    WHERE a.health_med_operation_item_id IN :thai_operation_ids
),
selected_vn AS (
    SELECT DISTINCT vn FROM selected_ops WHERE vn IS NOT NULL
),
-- Denominator uses every operation for the VN, even other items and service dates.
weights AS (
    SELECT a.health_med_service_operation_id AS op_id,
           NULLIF(TRIM(h.vn),'') AS vn,
           CASE WHEN a.health_med_operation_item_id IN (8,9) THEN '3002651'
                WHEN a.health_med_operation_item_id = 7 THEN '3002653'
                WHEN a.health_med_operation_item_id = 10 THEN '3002654'
                ELSE NULLIF(TRIM(a.service_icode),'') END AS billing_icode,
           COALESCE(a.service_price,0) AS service_weight
    FROM selected_vn v
    JOIN health_med_service h ON h.vn = v.vn
    JOIN health_med_service_operation a ON a.health_med_service_id = h.health_med_service_id
    UNION ALL
    SELECT a.health_med_service_operation_id, NULL,
           CASE WHEN a.health_med_operation_item_id IN (8,9) THEN '3002651'
                WHEN a.health_med_operation_item_id = 7 THEN '3002653'
                WHEN a.health_med_operation_item_id = 10 THEN '3002654'
                ELSE NULLIF(TRIM(a.service_icode),'') END,
           COALESCE(a.service_price,0)
    FROM selected_ops x JOIN health_med_service_operation a
      ON a.health_med_service_operation_id=x.op_id
    WHERE x.vn IS NULL
),
packages AS (
    SELECT vn, billing_icode, SUM(service_weight) AS total_weight
    FROM weights WHERE vn IS NOT NULL AND billing_icode IS NOT NULL
    GROUP BY vn, billing_icode
),
bills AS (
    SELECT r.vn, r.icode, SUM(r.sum_price) AS amount
    FROM selected_vn v JOIN opitemrece r ON r.vn=v.vn
    GROUP BY r.vn, r.icode
),
allocation_rows AS (
    SELECT x.*, w.billing_icode, w.service_weight,
           CASE WHEN x.vn IS NULL THEN 'missing_vn'
                WHEN w.billing_icode IS NULL THEN 'missing_code'
                WHEN b.amount IS NULL THEN 'missing_bill'
                WHEN COALESCE(k.total_weight,0)<=0 THEN 'no_weight'
                ELSE 'allocated' END AS allocation_status,
           CASE WHEN k.total_weight>0 AND b.amount IS NOT NULL
                THEN CAST(b.amount AS DECIMAL(24,8))*w.service_weight/k.total_weight
                ELSE 0 END AS allocated
    FROM selected_ops x JOIN weights w ON w.op_id=x.op_id
    LEFT JOIN packages k ON k.vn=x.vn AND k.billing_icode=w.billing_icode
    LEFT JOIN bills b ON b.vn=x.vn AND b.icode=w.billing_icode
)
SELECT l.provider_id, hp.health_med_provider_full_name AS provider_name,
       l.operation_id, i.health_med_operation_item_name AS operation_name,
       l.billing_icode, l.pttype, pt.name AS pttype_name,
       COUNT(*) AS operation_count, COUNT(DISTINCT l.vn) AS visit_count,
       COUNT(DISTINCT l.hn) AS patient_count, SUM(l.minutes) AS total_minutes,
       ROUND(SUM(l.service_weight),2) AS base_value,
       ROUND(SUM(l.allocated),2) AS allocated_revenue,
       SUM(CASE WHEN l.allocation_status <> 'allocated' THEN 1 ELSE 0 END) AS issue_count
FROM allocation_rows l
LEFT JOIN health_med_provider hp ON hp.health_med_provider_id=l.provider_id
LEFT JOIN health_med_operation_item i ON i.health_med_operation_item_id=l.operation_id
LEFT JOIN pttype pt ON pt.pttype=l.pttype
GROUP BY l.provider_id,hp.health_med_provider_full_name,l.operation_id,
         i.health_med_operation_item_name,l.billing_icode,l.pttype,pt.name
ORDER BY allocated_revenue DESC,l.provider_id,l.operation_id,l.billing_icode,l.pttype;
