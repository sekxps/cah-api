WITH params AS (
    SELECT CAST(:start_date AS DATE) AS date_from,
           DATE_ADD(CAST(:end_date AS DATE), INTERVAL 1 DAY) AS date_until,
           NULLIF(TRIM(:main_dep), '') AS dep, :scope AS report_scope
),
eligible AS (
    SELECT h.vn, NULLIF(TRIM(h.hn),'') AS hn,
           CASE WHEN o.pttype='30' THEN 'SSS' ELSE 'UC' END AS right_group
    FROM health_med_service h
    JOIN ovst o ON o.vn=h.vn
    CROSS JOIN params p
    WHERE h.service_date>=p.date_from AND h.service_date<p.date_until
      AND NULLIF(TRIM(h.vn),'') IS NOT NULL
      AND (p.dep IS NULL OR o.main_dep=p.dep)
      AND o.pttype IN ('80','77','62','56','86','59','71','53','74','30')
      AND (p.report_scope='all_services' OR
          (p.report_scope='thai_items' AND EXISTS (
              SELECT 1 FROM health_med_service_operation a
              WHERE a.health_med_service_id=h.health_med_service_id
                AND a.health_med_operation_item_id IN :thai_operation_ids
          )))
),
-- One row per VN. Do not assign a patient if HNs conflict.
visits AS (
    SELECT vn, MIN(right_group) AS right_group,
           CASE WHEN COUNT(DISTINCT hn)=1 THEN MIN(hn) END AS hn
    FROM eligible
    GROUP BY vn
    HAVING COUNT(DISTINCT right_group)=1
),
per_visit AS (
    SELECT v.vn,v.hn,v.right_group,COUNT(r.icode) AS fee_lines,
           SUM(COALESCE(r.qty,0)) AS fee_qty,
           SUM(COALESCE(r.sum_price,0)) AS fee_amount
    FROM visits v
    LEFT JOIN opitemrece r ON r.vn=v.vn AND r.icode='3002645'
    GROUP BY v.vn,v.hn,v.right_group
),
classified AS (
    SELECT f.*, CASE WHEN fee_amount>0 THEN 'positive' ELSE 'non_positive' END AS payment_group
    FROM per_visit f
),
buckets AS (
    SELECT 1 AS seq,'UC' AS right_group,'positive' AS payment_group
    UNION ALL SELECT 2,'UC','non_positive'
    UNION ALL SELECT 3,'SSS','positive'
    UNION ALL SELECT 4,'SSS','non_positive'
    UNION ALL SELECT 5,'ALL','ALL'
)
SELECT b.right_group,b.payment_group,
       COUNT(DISTINCT c.hn) AS patient_count,
       COUNT(c.vn) AS visit_count,
       COALESCE(SUM(c.fee_qty),0) AS fee_qty,
       ROUND(COALESCE(SUM(c.fee_amount),0),2) AS fee_amount,
       ROUND(SUM(c.fee_amount)/NULLIF(COUNT(c.vn),0),2) AS avg_fee_per_visit,
       COUNT(CASE WHEN c.fee_lines=0 THEN 1 END) AS no_fee_visits,
       COUNT(CASE WHEN c.fee_lines>0 AND c.fee_amount=0 THEN 1 END) AS zero_fee_visits,
       COUNT(CASE WHEN c.fee_amount<0 THEN 1 END) AS negative_fee_visits,
       COUNT(CASE WHEN c.vn IS NOT NULL AND c.hn IS NULL THEN 1 END) AS unresolved_hn_visits
FROM buckets b LEFT JOIN classified c
  ON b.seq=5 OR (c.right_group=b.right_group AND c.payment_group=b.payment_group)
GROUP BY b.seq,b.right_group,b.payment_group
ORDER BY b.seq;
