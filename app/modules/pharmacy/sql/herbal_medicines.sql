SELECT
    x.icode AS drug_code,
    x.drug_name,
    COUNT(*) AS dispensing_count,
    COUNT(DISTINCT x.vn) AS visit_count,
    SUM(COALESCE(x.qty, 0)) AS total_quantity,
    ROUND(AVG(x.unitprice), 2) AS average_unit_price,
    SUM(COALESCE(x.sum_price, 0)) AS total_amount,
    SUM(CASE WHEN x.prescriber_type = 'physician' THEN 1 ELSE 0 END)
        AS physician_dispensing_count,
    SUM(CASE WHEN x.prescriber_type = 'physician' THEN COALESCE(x.qty, 0) ELSE 0 END)
        AS physician_quantity,
    SUM(CASE WHEN x.prescriber_type = 'nurse' THEN 1 ELSE 0 END)
        AS nurse_dispensing_count,
    SUM(CASE WHEN x.prescriber_type = 'nurse' THEN COALESCE(x.qty, 0) ELSE 0 END)
        AS nurse_quantity,
    SUM(CASE WHEN x.prescriber_type = 'thai_medicine' THEN 1 ELSE 0 END)
        AS thai_medicine_dispensing_count,
    SUM(CASE WHEN x.prescriber_type = 'thai_medicine' THEN COALESCE(x.qty, 0) ELSE 0 END)
        AS thai_medicine_quantity
FROM (
    SELECT
        op.vn,
        op.icode,
        di.name AS drug_name,
        op.qty,
        op.unitprice,
        op.sum_price,
        CASE
            WHEN op.doctor IN ('238', '0268', '0269', '0270') THEN 'thai_medicine'
            WHEN d.position_id IN (5, 42, 43) THEN 'nurse'
            WHEN d.licenseno LIKE :physician_license_prefix AND d.active = 'Y' THEN 'physician'
            ELSE 'unclassified'
        END AS prescriber_type
    FROM opitemrece op
    LEFT JOIN doctor d ON d.code = op.doctor
    LEFT JOIN drugitems di ON di.icode = op.icode
    INNER JOIN ovst o ON o.vn = op.vn
    WHERE op.icode IN (
        '1590034', '1000466', '1660005', '1590031',
        '1550013', '1550011', '1660103', '1590025',
        '1580017', '1580005', '1590027', '1580009',
        '1510003', '1560001', '1580011', '1000147',
        '1650066', '1650069', '1580020', '1520144',
        '1570014', '1590036', '1550007', '1590038',
        '1580019', '1590032', '1650060', '1600034',
        '1650062', '1650064', '1660179', '1580021',
        '1580018', '1580016', '1550012'
    )
      AND o.vstdate >= :start_date
      AND o.vstdate < :end_date
) x
GROUP BY x.icode, x.drug_name
ORDER BY total_amount DESC
