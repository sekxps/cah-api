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
per_service AS (
    SELECT s.service_id, s.vn, s.hn, s.matched_vn,
           COUNT(a.health_med_service_operation_id) AS all_ops,
           SUM(CASE WHEN a.health_med_operation_item_id IN :thai_operation_ids
                    THEN 1 ELSE 0 END) AS thai_ops,
           SUM(CASE WHEN a.health_med_operation_item_id IN :thai_operation_ids
                    THEN COALESCE(a.service_price,0) ELSE 0 END) AS thai_base,
           SUM(CASE WHEN a.health_med_operation_item_id IN :thai_operation_ids
                    THEN COALESCE(a.health_med_service_operation_time_minute,0) ELSE 0 END) AS thai_minutes,
           SUM(COALESCE(a.service_price,0)) AS all_base,
           SUM(COALESCE(a.health_med_service_operation_time_minute,0)) AS all_minutes
    FROM services s
    LEFT JOIN health_med_service_operation a ON a.health_med_service_id = s.service_id
    GROUP BY s.service_id, s.vn, s.hn, s.matched_vn
)
SELECT COUNT(CASE WHEN thai_ops > 0 THEN 1 END) AS total_services,
       COUNT(DISTINCT CASE WHEN thai_ops > 0 THEN vn END) AS total_visits,
       COUNT(DISTINCT CASE WHEN thai_ops > 0 THEN hn END) AS total_patients,
       COALESCE(SUM(thai_ops),0) AS total_procedures,
       ROUND(COALESCE(SUM(thai_base),0),2) AS base_value,
       COALESCE(SUM(thai_minutes),0) AS total_minutes,
       COUNT(*) AS all_services,
       COUNT(DISTINCT vn) AS all_visits,
       COUNT(DISTINCT hn) AS all_patients,
       COALESCE(SUM(all_ops),0) AS all_procedures,
       ROUND(COALESCE(SUM(all_base),0),2) AS all_base_value,
       COALESCE(SUM(all_minutes),0) AS all_minutes,
       COUNT(CASE WHEN all_ops = 0 THEN 1 END) AS services_without_operation,
       COUNT(CASE WHEN matched_vn IS NULL THEN 1 END) AS unmatched_services,
       COALESCE(SUM(all_ops - thai_ops),0) AS excluded_procedures
FROM per_service;
