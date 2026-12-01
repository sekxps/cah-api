WITH service_rows AS (
    SELECT
        hms.health_med_service_id,
        hms.service_date,
        hms.hn,
        hms.vn,
        hmso.health_med_provider_id,
        hp.health_med_provider_fname AS provider_name,
        hmso.health_med_operation_item_id,
        hmoi.health_med_operation_item_name AS operation_name,
        hmso.health_med_organ_id,
        CASE
            WHEN hmso.health_med_organ_id = 0 THEN 'Unspecified organ code'
            ELSE COALESCE(hmo.health_med_organ_name, 'Organ not found')
        END AS organ_name,
        hmso.service_icode,
        COALESCE(hmso.service_price, 0) AS service_weight,
        v.pttype,
        pt.name AS pttype_name,
        CASE
            WHEN hmso.health_med_operation_item_id IN (8, 9) THEN '3002651'
            WHEN hmso.health_med_operation_item_id = 7 THEN '3002653'
            WHEN hmso.health_med_operation_item_id = 10 THEN '3002654'
            ELSE NULLIF(TRIM(hmso.service_icode), '')
        END AS billing_icode
    FROM health_med_service hms
    INNER JOIN health_med_service_operation hmso
        ON hmso.health_med_service_id = hms.health_med_service_id
    LEFT JOIN health_med_operation_item hmoi
        ON hmoi.health_med_operation_item_id = hmso.health_med_operation_item_id
    LEFT JOIN health_med_organ hmo
        ON hmo.health_med_organ_id = hmso.health_med_organ_id
    LEFT JOIN health_med_provider hp
        ON hp.health_med_provider_id = hmso.health_med_provider_id
    INNER JOIN ovst v ON v.vn = hms.vn
    LEFT JOIN pttype pt ON pt.pttype = v.pttype
    WHERE hms.service_date >= :start_date
      AND hms.service_date < :end_date
      AND v.main_dep = :main_dep
      AND (v.an IS NULL OR v.an = '')
),
service_group AS (
    SELECT
        vn, hn, pttype, pttype_name,
        health_med_provider_id, provider_name,
        health_med_operation_item_id, operation_name,
        health_med_organ_id, organ_name, billing_icode,
        COUNT(*) AS operation_count,
        SUM(service_weight) AS service_weight
    FROM service_rows
    GROUP BY
        vn, hn, pttype, pttype_name,
        health_med_provider_id, provider_name,
        health_med_operation_item_id, operation_name,
        health_med_organ_id, organ_name, billing_icode
),
billing_group AS (
    SELECT o.vn, o.icode, SUM(o.sum_price) AS billed_amount
    FROM opitemrece o
    INNER JOIN ovst v ON v.vn = o.vn
    WHERE v.vstdate >= :start_date
      AND v.vstdate < :end_date
      AND v.main_dep = :main_dep
      AND (v.an IS NULL OR v.an = '')
    GROUP BY o.vn, o.icode
),
weight_total AS (
    -- Share the billing package denominator across all procedures and organs.
    SELECT vn, billing_icode, SUM(service_weight) AS total_weight
    FROM service_group
    WHERE billing_icode IS NOT NULL
    GROUP BY vn, billing_icode
),
allocated AS (
    SELECT
        sg.*,
        bg.billed_amount,
        wt.total_weight,
        CASE
            WHEN bg.billed_amount IS NOT NULL AND wt.total_weight > 0
            THEN bg.billed_amount * sg.service_weight / wt.total_weight
            ELSE 0
        END AS allocated_revenue,
        CASE
            WHEN sg.billing_icode IS NULL THEN 'missing_billing_code'
            WHEN bg.vn IS NULL THEN 'billing_not_found'
            WHEN wt.total_weight <= 0 THEN 'missing_base_value'
            ELSE 'allocated'
        END AS allocation_status
    FROM service_group sg
    LEFT JOIN billing_group bg ON bg.vn = sg.vn AND bg.icode = sg.billing_icode
    LEFT JOIN weight_total wt ON wt.vn = sg.vn AND wt.billing_icode = sg.billing_icode
)
SELECT
    COALESCE(health_med_provider_id, 0) AS provider_id,
    COALESCE(provider_name, 'Unspecified provider') AS provider_name,
    COALESCE(health_med_operation_item_id, 0) AS operation_id,
    COALESCE(operation_name, 'Unspecified procedure') AS operation_name,
    health_med_organ_id AS organ_id,
    organ_name,
    COALESCE(billing_icode, '') AS billing_icode,
    COALESCE(pttype, '') AS pttype,
    COALESCE(pttype_name, '') AS pttype_name,
    SUM(operation_count) AS procedure_count,
    COUNT(DISTINCT vn) AS visit_count,
    COUNT(DISTINCT hn) AS patient_count,
    SUM(service_weight) AS base_value,
    ROUND(SUM(allocated_revenue), 2) AS allocated_revenue,
    SUM(CASE WHEN allocation_status <> 'allocated' THEN operation_count ELSE 0 END) AS issue_count,
    CASE
        WHEN SUM(CASE WHEN allocation_status <> 'allocated' THEN operation_count ELSE 0 END) = 0
            THEN 'allocated'
        ELSE 'requires_review'
    END AS allocation_status
FROM allocated
GROUP BY
    health_med_provider_id, provider_name,
    health_med_operation_item_id, operation_name,
    health_med_organ_id, organ_name,
    billing_icode, pttype, pttype_name
ORDER BY allocated_revenue DESC, provider_name, operation_name, organ_name
