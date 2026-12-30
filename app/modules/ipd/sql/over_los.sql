WITH stays AS (
    SELECT i.an, i.dchdate AS discharge_date, i.drg, i.ward,
        p.name AS insurance, i.rw, i.adjrw,
        CAST(
            CASE
                WHEN s.los >= 0 THEN s.los
                WHEN i.regdate < i.dchdate THEN DATEDIFF(i.dchdate, i.regdate)
                WHEN i.regdate = i.dchdate THEN 1
                ELSE NULL
            END AS DECIMAL(18, 3)
        ) AS patient_days
    FROM ipt i
    LEFT JOIN an_stat s ON s.an = i.an
    LEFT JOIN pttype p ON p.pttype = i.pttype
    WHERE i.dchdate >= :start_date AND i.dchdate < :end_date
)
SELECT * FROM stays
WHERE patient_days > :min_days
ORDER BY patient_days DESC, an
