WITH discharges AS (
    SELECT
        SUBSTR(i.dchdate, 1, 7) AS discharge_month,
        CASE
            WHEN p.pcode = 'A1' AND p.pttype_std_code = '9100'
                AND p.hipdata_code IN ('A1', 'SSS') THEN 'PAY'
            WHEN p.pcode IN ('A1', 'A9')
                OR p.pttype_std_code IN ('6100', '8100', '8301', '8400') THEN 'OTH'
            WHEN p.hipdata_code IN ('UCS', 'WEL') THEN 'UCS'
            WHEN p.hipdata_code = 'OFC' THEN 'OFC'
            WHEN p.hipdata_code IN ('SSS', 'SSI') THEN 'SSS'
            WHEN p.hipdata_code = 'LGO' THEN 'LGO'
            ELSE 'OTH'
        END AS scheme,
        CAST(COALESCE(i.adjrw, 0) AS DECIMAL(18, 5)) AS adj_rw,
        CAST(
            CASE
                WHEN s.los >= 0 THEN s.los
                WHEN i.regdate < i.dchdate THEN DATEDIFF(i.dchdate, i.regdate)
                WHEN i.regdate = i.dchdate THEN 1
                ELSE 0
            END AS DECIMAL(18, 3)
        ) AS patient_days
    FROM ipt i
    LEFT JOIN an_stat s ON s.an = i.an
    LEFT JOIN pttype p ON p.pttype = i.pttype
    WHERE i.dchdate >= :start_date
      AND i.dchdate < :end_date
)
SELECT
    discharge_month,
    scheme,
    COUNT(*) AS cases,
    SUM(adj_rw) AS adj_rw,
    SUM(patient_days) AS patient_days
FROM discharges
GROUP BY discharge_month, scheme
