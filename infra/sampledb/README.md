# Sample data

`sampledb.csv` is the demo dataset for the `sampledb` service: 100 products (SKUs) of a beauty
supply chain, with price, sales, stock, suppliers, shipping, defects and costs.

**The file is not committed.** Its license is not confirmed and this repository is public.

## Get the file

1. Download the CSV. It appears to be "Supply Chain Analysis" by `harshsingh2209` on Kaggle
   (100 rows, 24 columns). Check the license there.
2. Add the `Order date` column from the repo root (needs only bash and GNU `date`):

```bash
bash infra/sampledb/tools/add-order-date.sh <downloaded.csv> > infra/sampledb/sampledb.csv
```

3. Load it. This deletes and recreates only the sample database:

```bash
bin/dev reset-sampledb
```

The seed (`10-seed.sh`) runs only when the volume is new. Without `sampledb.csv` it loads the small
synthetic `fixtures/sampledb.fixture.csv` instead (see below) and logs which file it used
(`bin/dev logs sampledb`). If neither file is readable or the header is wrong, the table is created
empty and the log says so. If the first start failed halfway, run `bin/dev reset-sampledb`.

Scripts placed directly in this folder are run by the Postgres image at first start; keep helper
scripts in `tools/`.

## CI / e2e fixture

`fixtures/sampledb.fixture.csv` is committed: 12 made-up rows (3 cosmetics, 4 haircare, 5 skincare)
with the same columns as the real file. It is written for this repository and holds nothing from
`sampledb.csv`. CI has no copy of the real dataset, so e2e tests run against the fixture. Revenue
totals by product type: cosmetics 3500.75, haircare 8500.75, skincare 20001.00.

## `Order date` is made up

The original data has no dates. The script adds one to each row so time-based questions
("revenue by month") can be demoed. The rule is fixed, so everyone gets the same file:

`2025-12-01 + (SKU number * 37 mod 365) days`

Trends over time in this dataset therefore mean nothing. Don't present them as real results.
