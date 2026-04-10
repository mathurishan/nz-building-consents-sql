# NZ Building Consents: SQL Analytics Case Study

## Business Context

Building consents are one of New Zealand's most closely watched economic indicators. They signal future construction activity, housing supply pipeline health, and regional development momentum. For councils, developers, and policy analysts, understanding where consents are rising, falling, or concentrating is essential for workforce planning, infrastructure investment, and housing affordability strategy.

This project analyses Stats NZ building consent data from 1990 to December 2025 using a normalised star schema in SQLite and 10 analytical SQL queries designed to answer the questions a regional planner, housing analyst, or executive decision-maker would ask.

## Data Source

**Stats NZ — Building Consents Issued (December 2025 release)**

- Regional monthly data: 1,371,005 rows covering 16 regions across 35 years
- Territorial authority monthly data: 4,268,897 rows covering 67 territorial authorities
- Three measures per record: number of consents, value (NZD), and floor area (sqm)
- 26 building type categories from standalone houses to commercial and industrial buildings
- Date range: April 1990 to December 2025

## Schema

The database uses a **star schema** with four dimension tables and two fact tables (one per geographic granularity):

| Table | Rows | Description |
|---|---|---|
| `dim_date` | 729 | Year, quarter, month, NZ summer flag |
| `dim_region` | 22 | 16 regions + 6 aggregate groupings (NZ, North/South Island) |
| `dim_authority` | 69 | 67 territorial authorities mapped to parent regions |
| `dim_building_type` | 26 | Building categories with residential and aggregate flags |
| `fact_region_consents` | 453,624 | Monthly consents pivoted into number, value, and floor area |
| `fact_ta_consents` | 1,421,448 | Same structure at territorial authority level |

The raw CSV data is in long format (one row per measure type). The ETL script pivots this into a wide fact table with `number_of_consents`, `value_nzd`, and `floor_area_sqm` as separate columns per observation.

## Analysis Questions

1. **Regional Pipeline Overview** — Which regions drove the most construction value in 2025?
2. **Year-over-Year Growth** — Where is consent momentum accelerating vs stalling (2020–2025)?
3. **COVID Impact and Recovery** — How did pandemic disruption and recovery reshape consent volumes?
4. **Dwelling Type Mix Shift** — Are townhouses and apartments displacing standalone houses?
5. **Seasonal Patterns** — Which months are peak and trough for consent activity?
6. **Top 10 Territorial Authorities** — Which councils processed the most consent value in 2025?
7. **Hamilton / Waikato Deep Dive** — How does Hamilton compare to the national trend?
8. **High-Value Consent Analysis** — Which regions sit in the premium value segment?
9. **Supply Concentration Risk** — What share of national dwelling supply comes from just 3 regions?
10. **Quarterly Executive Summary** — A reusable view with QoQ and YoY metrics for any quarter.

## Key Findings

- **Auckland dominated the 2025 pipeline** with $9,747M in new building consent value — more than double Canterbury ($4,043M) and triple Waikato ($2,015M). Auckland alone accounted for 16,108 new consents.
- **The dwelling type mix has fundamentally shifted.** Standalone houses dropped from 70.2% of new dwelling consents in 2015 to 45.4% in 2025, while townhouses surged from 13.5% to 44.1%. In 2023, townhouses overtook houses for the first time nationally.
- **COVID barely dented national consent numbers** — average monthly consents actually rose from 3,647 (2019) to 3,717 (2020) — but the recovery period (2021–22) spiked to 4,529/month before pulling back to 3,277/month in the recent period (2023–25).
- **Supply concentration is increasing.** Auckland, Canterbury, and Waikato accounted for 70.9% of all new dwelling consents in 2025, up from 62.3% in 2017. The same three regions have topped the list for the entire decade.
- **Wellington showed the sharpest recent rebound**, growing 17.0% YoY in 2025 after falling 36.3% in 2023 and 23.9% in 2024. Southland (+25.9%) and Nelson (+25.2%) also posted strong recoveries.
- **November is the busiest month** for consent activity (avg 3,931 consents, 2015–2025), while January is the quietest (avg 2,594), consistent with the NZ construction calendar where activity slows over the summer holiday break.

## How to Run

```bash
pip install tabulate
python build_database.py
python run_queries.py
```

The database builds in under 5 minutes. Query results are saved to `outputs/query_results.txt`.

## Project Structure

```
nz-building-consents-sql/
├── README.md
├── build_database.py          # ETL: CSV → SQLite star schema
├── run_queries.py             # Execute queries and save formatted output
├── nz_building_consents.db    # SQLite database (generated)
├── data/
│   ├── Building consents by region (Monthly).csv
│   └── Building consents by territorial authority (Monthly).csv
├── queries/
│   ├── analysis_queries.sql   # 10 analytical queries
│   └── create_view.sql        # Executive summary view DDL
└── outputs/
    └── query_results.txt      # Formatted query results
```

## Skills Demonstrated

- Star schema design and dimensional modelling
- ETL pipeline development (Python → SQLite)
- Window functions: `LAG()`, `RANK()`, `NTILE()`, moving averages (`ROWS BETWEEN`)
- Common Table Expressions (CTEs) and subqueries
- Time-series analysis: YoY and QoQ percentage changes
- `CASE WHEN` for period grouping and classification
- Percentage-of-total calculations with `SUM() OVER (PARTITION BY)`
- `CREATE VIEW` for reusable executive reporting
- Data pivoting from long to wide format
- Multi-table JOINs across dimension and fact tables

## Author

Ishan Mathur — [Portfolio](https://mathurishan.github.io) | [LinkedIn](https://linkedin.com/in/mathurishan)
