-- ============================================================================
-- Quarterly Executive Summary View
-- ============================================================================
-- Creates a reusable view that any manager can query to get a snapshot of
-- building consent activity for any quarter: total consents, total value,
-- average floor area, QoQ and YoY percentage changes, and the top region.
-- ============================================================================

DROP VIEW IF EXISTS vw_quarterly_executive;

CREATE VIEW vw_quarterly_executive AS
WITH quarterly_totals AS (
    SELECT
        d.year,
        d.quarter,
        SUM(f.number_of_consents)                   AS total_consents,
        ROUND(SUM(f.value_nzd) / 1e6, 1)           AS total_value_millions,
        ROUND(
            SUM(f.floor_area_sqm)
            / NULLIF(SUM(f.number_of_consents), 0),
            0
        )                                           AS avg_floor_area_sqm
    FROM fact_region_consents f
    JOIN dim_date d          ON f.date_id = d.date_id
    JOIN dim_region r        ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE r.region_name = 'New Zealand'
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
    GROUP BY d.year, d.quarter
),
with_changes AS (
    SELECT
        year,
        quarter,
        total_consents,
        total_value_millions,
        avg_floor_area_sqm,
        ROUND(
            (total_consents - LAG(total_consents, 1)
                OVER (ORDER BY year, quarter))
            * 100.0
            / NULLIF(LAG(total_consents, 1)
                OVER (ORDER BY year, quarter), 0),
            1
        )                                           AS qoq_consents_pct,
        ROUND(
            (total_consents - LAG(total_consents, 4)
                OVER (ORDER BY year, quarter))
            * 100.0
            / NULLIF(LAG(total_consents, 4)
                OVER (ORDER BY year, quarter), 0),
            1
        )                                           AS yoy_consents_pct,
        ROUND(
            (total_value_millions - LAG(total_value_millions, 4)
                OVER (ORDER BY year, quarter))
            * 100.0
            / NULLIF(LAG(total_value_millions, 4)
                OVER (ORDER BY year, quarter), 0),
            1
        )                                           AS yoy_value_pct
    FROM quarterly_totals
),
top_region_per_quarter AS (
    SELECT
        d.year,
        d.quarter,
        r.region_name,
        SUM(f.value_nzd)                            AS region_value,
        RANK() OVER (
            PARTITION BY d.year, d.quarter
            ORDER BY SUM(f.value_nzd) DESC
        )                                           AS rk
    FROM fact_region_consents f
    JOIN dim_date d          ON f.date_id = d.date_id
    JOIN dim_region r        ON f.region_id = r.region_id
    JOIN dim_building_type bt ON f.building_type_id = bt.building_type_id
    WHERE r.is_aggregate = 0
      AND bt.building_type_name = 'All buildings'
      AND f.consent_nature = 'New'
    GROUP BY d.year, d.quarter, r.region_name
)
SELECT
    wc.year,
    wc.quarter,
    wc.total_consents,
    wc.total_value_millions,
    wc.avg_floor_area_sqm,
    wc.qoq_consents_pct,
    wc.yoy_consents_pct,
    wc.yoy_value_pct,
    tr.region_name                                  AS top_region_by_value
FROM with_changes wc
LEFT JOIN top_region_per_quarter tr
    ON wc.year = tr.year
    AND wc.quarter = tr.quarter
    AND tr.rk = 1;
