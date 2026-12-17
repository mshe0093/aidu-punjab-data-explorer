-- ============================================================================
-- AIDU Punjab District Socio-Economic & Development Explorer (PROJ-01)
-- Week 2 (ASG-01): SQL Exploration, Aggregation & Data-Integrity Queries
-- ============================================================================

-- Q1: Schema Row Counts & Coverage Verification
SELECT 'districts' AS table_name, COUNT(*) AS row_count FROM districts
UNION ALL
SELECT 'indicators', COUNT(*) FROM indicators
UNION ALL
SELECT 'observations', COUNT(*) FROM observations;

-- Q2: Data Integrity Check — Inspect All Structural NULL Observations
SELECT
    d.district_name,
    d.division_name,
    i.indicator_code,
    o.year,
    o.data_note
FROM observations o
INNER JOIN districts d ON o.district_id = d.district_id
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
WHERE o.value IS NULL
ORDER BY o.year, d.district_name;

-- Q3: District Coverage Completeness per Indicator & Year
SELECT
    i.sector,
    i.indicator_code,
    o.year,
    COUNT(o.observation_id) AS total_rows,
    COUNT(o.value) AS non_null_rows,
    SUM(CASE WHEN o.value IS NULL THEN 1 ELSE 0 END) AS null_rows
FROM observations o
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
GROUP BY i.sector, i.indicator_code, o.year
ORDER BY i.sector, i.indicator_code, o.year;

-- Q4: Top 5 and Bottom 5 Districts by 2017 Overall Literacy Ratio (with Gender Gap)
SELECT
    d.district_name,
    d.division_name,
    MAX(CASE WHEN i.indicator_code = 'literacy_rate_overall' THEN o.value END) AS literacy_2017_pct,
    MAX(CASE WHEN i.indicator_code = 'literacy_rate_male'    THEN o.value END) AS male_pct,
    MAX(CASE WHEN i.indicator_code = 'literacy_rate_female'  THEN o.value END) AS female_pct,
    ROUND(
        MAX(CASE WHEN i.indicator_code = 'literacy_rate_male'   THEN o.value END) -
        MAX(CASE WHEN i.indicator_code = 'literacy_rate_female' THEN o.value END),
        1
    ) AS gender_gap_pp
FROM observations o
INNER JOIN districts d ON o.district_id = d.district_id
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
WHERE o.year = 2017
  AND i.indicator_code IN ('literacy_rate_overall', 'literacy_rate_male', 'literacy_rate_female')
GROUP BY d.district_id, d.district_name, d.division_name
ORDER BY literacy_2017_pct DESC;

-- Q5: Largest Literacy Gains Between 1998 and 2017 Censuses (Self-Join Across Years)
SELECT
    d.district_name,
    d.division_name,
    o98.value AS literacy_1998_pct,
    o17.value AS literacy_2017_pct,
    ROUND(o17.value - o98.value, 1) AS gain_percentage_points
FROM observations o17
INNER JOIN observations o98
    ON o17.district_id = o98.district_id
   AND o17.indicator_id = o98.indicator_id
INNER JOIN districts d ON o17.district_id = d.district_id
INNER JOIN indicators i ON o17.indicator_id = i.indicator_id
WHERE i.indicator_code = 'literacy_rate_overall'
  AND o98.year = 1998
  AND o17.year = 2017
  AND o98.value IS NOT NULL
ORDER BY gain_percentage_points DESC
LIMIT 10;

-- Q6: Division-Level Socio-Economic Summary (Literacy, U5 Mortality & Hospital Capacity)
SELECT
    d.division_name,
    COUNT(DISTINCT d.district_id) AS district_count,
    ROUND(AVG(CASE WHEN i.indicator_code = 'literacy_rate_overall' AND o.year = 2017 THEN o.value END), 2) AS avg_literacy_2017_pct,
    ROUND(AVG(CASE WHEN i.indicator_code = 'under_five_mortality_rate' THEN o.value END), 2) AS avg_u5_mortality_per_1k,
    CAST(SUM(CASE WHEN i.indicator_code = 'hospitals_reporting_count' THEN o.value END) AS INTEGER) AS total_hospitals,
    CAST(SUM(CASE WHEN i.indicator_code = 'isolation_beds_allocated' THEN o.value END) AS INTEGER) AS isolation_beds,
    CAST(SUM(CASE WHEN i.indicator_code = 'hdu_beds_allocated' THEN o.value END) AS INTEGER) AS hdu_beds,
    CAST(SUM(CASE WHEN i.indicator_code = 'ventilators_allocated' THEN o.value END) AS INTEGER) AS ventilators
FROM districts d
LEFT JOIN observations o ON d.district_id = o.district_id
LEFT JOIN indicators i ON o.indicator_id = i.indicator_id
GROUP BY d.division_name
ORDER BY avg_literacy_2017_pct DESC;

-- Q7: Highest-Risk Districts for Early Childhood Mortality (U5MR >= 85 per 1,000 live births)
SELECT
    d.district_name,
    d.division_name,
    MAX(CASE WHEN i.indicator_code = 'infant_mortality_rate'     THEN o.value END) AS imr,
    MAX(CASE WHEN i.indicator_code = 'child_mortality_rate'      THEN o.value END) AS cmr,
    MAX(CASE WHEN i.indicator_code = 'under_five_mortality_rate' THEN o.value END) AS u5mr
FROM observations o
INNER JOIN districts d ON o.district_id = d.district_id
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
WHERE i.indicator_code IN ('infant_mortality_rate', 'child_mortality_rate', 'under_five_mortality_rate')
GROUP BY d.district_id, d.district_name, d.division_name
HAVING MAX(CASE WHEN i.indicator_code = 'under_five_mortality_rate' THEN o.value END) >= 85
ORDER BY u5mr DESC;

-- Q8: Hospital Capacity & Bed Utilization Rate by District (Top 10 by Total Allocated Capacity)
SELECT
    d.district_name,
    d.division_name,
    CAST(MAX(CASE WHEN i.indicator_code = 'hospitals_reporting_count' THEN o.value END) AS INTEGER) AS hospitals,
    CAST(MAX(CASE WHEN i.indicator_code = 'isolation_beds_allocated'  THEN o.value END) AS INTEGER) AS iso_alloc,
    CAST(MAX(CASE WHEN i.indicator_code = 'hdu_beds_allocated'        THEN o.value END) AS INTEGER) AS hdu_alloc,
    CAST(MAX(CASE WHEN i.indicator_code = 'ventilators_allocated'     THEN o.value END) AS INTEGER) AS vent_alloc,
    CAST(
        MAX(CASE WHEN i.indicator_code = 'isolation_beds_allocated' THEN o.value END) +
        MAX(CASE WHEN i.indicator_code = 'hdu_beds_allocated'       THEN o.value END) +
        MAX(CASE WHEN i.indicator_code = 'ventilators_allocated'    THEN o.value END)
    AS INTEGER) AS total_allocated,
    ROUND(
        100.0 * (
            MAX(CASE WHEN i.indicator_code = 'isolation_beds_filled' THEN o.value END) +
            MAX(CASE WHEN i.indicator_code = 'hdu_beds_filled'       THEN o.value END) +
            MAX(CASE WHEN i.indicator_code = 'ventilators_filled'    THEN o.value END)
        ) / NULLIF(
            MAX(CASE WHEN i.indicator_code = 'isolation_beds_allocated' THEN o.value END) +
            MAX(CASE WHEN i.indicator_code = 'hdu_beds_allocated'       THEN o.value END) +
            MAX(CASE WHEN i.indicator_code = 'ventilators_allocated'    THEN o.value END),
            0
        ),
        2
    ) AS utilization_pct
FROM observations o
INNER JOIN districts d ON o.district_id = d.district_id
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
WHERE o.year = 2020
GROUP BY d.district_id, d.district_name, d.division_name
ORDER BY total_allocated DESC
LIMIT 10;

-- Q9: Cross-Sector Gap Analysis — Low Literacy (<55%) Combined with High U5 Mortality (>=70)
SELECT
    d.district_name,
    d.division_name,
    MAX(CASE WHEN i.indicator_code = 'literacy_rate_overall' AND o.year = 2017 THEN o.value END) AS literacy_2017_pct,
    MAX(CASE WHEN i.indicator_code = 'under_five_mortality_rate' THEN o.value END) AS u5mr_per_1k,
    CAST(MAX(CASE WHEN i.indicator_code = 'ventilators_allocated' THEN o.value END) AS INTEGER) AS ventilators_alloc
FROM districts d
INNER JOIN observations o ON d.district_id = o.district_id
INNER JOIN indicators i ON o.indicator_id = i.indicator_id
GROUP BY d.district_id, d.district_name, d.division_name
HAVING literacy_2017_pct < 55.0
   AND u5mr_per_1k >= 70.0
ORDER BY u5mr_per_1k DESC, literacy_2017_pct ASC;
