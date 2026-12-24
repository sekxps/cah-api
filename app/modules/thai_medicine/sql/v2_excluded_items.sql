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
excluded AS (
    SELECT a.health_med_operation_item_id AS operation_id,
           a.health_med_operation_type_id AS type_id,
           COUNT(*) AS operation_count,COUNT(DISTINCT s.vn) AS visit_count,
           ROUND(SUM(COALESCE(a.service_price,0)),2) AS base_value
    FROM services s JOIN health_med_service_operation a
      ON a.health_med_service_id=s.service_id
    WHERE a.health_med_operation_item_id IS NULL
       OR a.health_med_operation_item_id NOT IN :thai_operation_ids
    GROUP BY a.health_med_operation_item_id,a.health_med_operation_type_id
)
SELECT e.*,i.health_med_operation_item_name AS operation_name
FROM excluded e LEFT JOIN health_med_operation_item i
  ON i.health_med_operation_item_id=e.operation_id
ORDER BY e.operation_count DESC,e.operation_id;
