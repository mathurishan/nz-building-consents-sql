# Data

The raw Stats NZ source CSVs are excluded from this repository because of their size (~930 MB combined).

To rerun the pipeline, download the **December 2025 release** of *Building Consents Issued* from Stats NZ and place these two files in this folder:

- `Building consents by region (Monthly).csv`
- `Building consents by territorial authority (Monthly).csv`

Source: https://www.stats.govt.nz/large-datasets/csv-files-for-download/

Then run:

```bash
python build_database.py
python run_queries.py
python generate_charts.py
```
