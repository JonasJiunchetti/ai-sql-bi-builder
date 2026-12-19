#!/usr/bin/env bash
# Creates and loads the demo table and its read-only role. Run once by the postgres image, when
# the volume is new. Keep it executable: the image runs executable scripts in their own shell.
set -euo pipefail

csv=/docker-entrypoint-initdb.d/sampledb.csv
fixture=/docker-entrypoint-initdb.d/fixtures/sampledb.fixture.csv
expected_header='Product type,SKU,Price,Availability,Number of products sold,Revenue generated,Customer demographics,Stock levels,Lead times,Order quantities,Shipping times,Shipping carriers,Shipping costs,Supplier name,Location,Lead time,Production volumes,Manufacturing lead time,Manufacturing costs,Inspection results,Defect rates,Transportation modes,Routes,Costs,Order date'

: "${SAMPLEDB_READER_PASSWORD:?is not set}"

run_psql() {
  psql -v ON_ERROR_STOP=1 --no-psqlrc --single-transaction \
    --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" "$@"
}

run_psql -v reader_password="$SAMPLEDB_READER_PASSWORD" -v db="$POSTGRES_DB" <<'SQL'
CREATE TABLE supply_chain_products (
    sku                     text PRIMARY KEY,
    product_type            text NOT NULL,
    price                   numeric NOT NULL,
    availability            integer NOT NULL,
    number_of_products_sold integer NOT NULL,
    revenue_generated       numeric NOT NULL,
    customer_demographics   text NOT NULL,
    stock_levels            integer NOT NULL,
    lead_times              integer NOT NULL,
    order_quantities        integer NOT NULL,
    shipping_times          integer NOT NULL,
    shipping_carriers       text NOT NULL,
    shipping_costs          numeric NOT NULL,
    supplier_name           text NOT NULL,
    location                text NOT NULL,
    lead_time               integer NOT NULL,
    production_volumes      integer NOT NULL,
    manufacturing_lead_time integer NOT NULL,
    manufacturing_costs     numeric NOT NULL,
    inspection_results      text NOT NULL,
    defect_rates            numeric NOT NULL,
    transportation_modes    text NOT NULL,
    routes                  text NOT NULL,
    costs                   numeric NOT NULL,
    order_date              date NOT NULL
);

COMMENT ON TABLE supply_chain_products IS 'Demo data: one row per product (SKU) of a beauty supply chain';
COMMENT ON COLUMN supply_chain_products.sku IS 'Product code, for example SKU0';
COMMENT ON COLUMN supply_chain_products.product_type IS 'One of: cosmetics, haircare, skincare';
COMMENT ON COLUMN supply_chain_products.price IS 'Unit price';
COMMENT ON COLUMN supply_chain_products.availability IS 'Availability, 1 to 100';
COMMENT ON COLUMN supply_chain_products.number_of_products_sold IS 'Units sold';
COMMENT ON COLUMN supply_chain_products.revenue_generated IS 'Total revenue of the product';
COMMENT ON COLUMN supply_chain_products.customer_demographics IS 'One of: Female, Male, Non-binary, Unknown';
COMMENT ON COLUMN supply_chain_products.stock_levels IS 'Units in stock';
COMMENT ON COLUMN supply_chain_products.lead_times IS 'Lead time in days. The source does not say how it differs from lead_time';
COMMENT ON COLUMN supply_chain_products.order_quantities IS 'Units ordered';
COMMENT ON COLUMN supply_chain_products.shipping_times IS 'Shipping time in days';
COMMENT ON COLUMN supply_chain_products.shipping_carriers IS 'One of: Carrier A, Carrier B, Carrier C';
COMMENT ON COLUMN supply_chain_products.shipping_costs IS 'Shipping cost';
COMMENT ON COLUMN supply_chain_products.supplier_name IS 'One of: Supplier 1, Supplier 2, Supplier 3, Supplier 4, Supplier 5';
COMMENT ON COLUMN supply_chain_products.location IS 'City. One of: Bangalore, Chennai, Delhi, Kolkata, Mumbai';
COMMENT ON COLUMN supply_chain_products.lead_time IS 'Lead time in days. The source does not say how it differs from lead_times';
COMMENT ON COLUMN supply_chain_products.production_volumes IS 'Units produced';
COMMENT ON COLUMN supply_chain_products.manufacturing_lead_time IS 'Manufacturing lead time in days';
COMMENT ON COLUMN supply_chain_products.manufacturing_costs IS 'Manufacturing cost';
COMMENT ON COLUMN supply_chain_products.inspection_results IS 'One of: Fail, Pass, Pending';
COMMENT ON COLUMN supply_chain_products.defect_rates IS 'Defect rate in percent, 0 to 5';
COMMENT ON COLUMN supply_chain_products.transportation_modes IS 'One of: Air, Rail, Road, Sea';
COMMENT ON COLUMN supply_chain_products.routes IS 'One of: Route A, Route B, Route C';
COMMENT ON COLUMN supply_chain_products.costs IS 'Total cost of the product';
COMMENT ON COLUMN supply_chain_products.order_date IS 'Order date. Made up for demos: trends over time mean nothing';

CREATE ROLE sample_reader LOGIN PASSWORD :'reader_password'
    NOSUPERUSER NOCREATEDB NOCREATEROLE CONNECTION LIMIT 20;
REVOKE ALL ON DATABASE :"db" FROM PUBLIC;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO sample_reader;
GRANT USAGE ON SCHEMA public TO sample_reader;
GRANT SELECT ON supply_chain_products TO sample_reader;
SQL

empty_table() {
  cat >&2 <<EOF
sampledb: WARNING: $1
sampledb: The demo table was created EMPTY. To load the data:
sampledb:   1. follow infra/sampledb/README.md to create infra/sampledb/sampledb.csv
sampledb:   2. run: bin/dev reset-sampledb
EOF
}

# The real dataset when present, else the small synthetic one that is committed (CI and e2e).
if [[ -r $csv ]]; then
  echo "sampledb: loading $csv"
elif [[ -r $fixture ]]; then
  csv=$fixture
  echo "sampledb: sampledb.csv not found, loading the synthetic fixture $fixture"
else
  empty_table "sampledb.csv is missing or not readable."
  exit 0
fi

IFS= read -r header < "$csv" || true
if [[ ${header%$'\r'} != "$expected_header" ]]; then
  empty_table "$(basename "$csv") does not have the expected columns (is 'Order date' missing?)."
  exit 0
fi

run_psql <<SQL
\copy supply_chain_products (product_type, sku, price, availability, number_of_products_sold, revenue_generated, customer_demographics, stock_levels, lead_times, order_quantities, shipping_times, shipping_carriers, shipping_costs, supplier_name, location, lead_time, production_volumes, manufacturing_lead_time, manufacturing_costs, inspection_results, defect_rates, transportation_modes, routes, costs, order_date) FROM '$csv' WITH (FORMAT csv, HEADER true)
ANALYZE supply_chain_products;
SQL
echo "sampledb: demo data loaded from $csv."
