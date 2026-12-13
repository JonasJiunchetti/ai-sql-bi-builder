# Sample data

`sampledb.csv` is the demo dataset for the `sampledb` service: 100 products (SKUs) of a beauty
supply chain, with price, sales, stock, suppliers, shipping, defects and costs.

**The file is not committed.** Its license is not confirmed and this repository is public.

## Get the file

1. Download the CSV. It appears to be "Supply Chain Analysis" by `harshsingh2209` on Kaggle
   (100 rows, 24 columns). Check the license there.
2. Add the `Order date` column from the repo root (needs only bash and GNU `date`):

```bash
bash infra/sampledb/add-order-date.sh <downloaded.csv> > infra/sampledb/sampledb.csv
```

## `Order date` is made up

The original data has no dates. The script adds one to each row so time-based questions
("revenue by month") can be demoed. The rule is fixed, so everyone gets the same file:

`2025-12-01 + (SKU number * 37 mod 365) days`

Trends over time in this dataset therefore mean nothing. Don't present them as real results.
