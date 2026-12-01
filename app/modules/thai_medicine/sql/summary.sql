SELECT
    COUNT(*) AS total_procedures,
    COUNT(DISTINCT hms.vn) AS total_visits,
    COUNT(DISTINCT hms.hn) AS total_patients,
    COALESCE(SUM(COALESCE(hmso.service_price, 0)), 0) AS base_value
FROM health_med_service hms
INNER JOIN health_med_service_operation hmso
    ON hmso.health_med_service_id = hms.health_med_service_id
INNER JOIN ovst v ON v.vn = hms.vn
WHERE hms.service_date >= :start_date
  AND hms.service_date < :end_date
  AND v.main_dep = :main_dep
  AND (v.an IS NULL OR v.an = '')
