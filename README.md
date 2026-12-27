# Retail data warehouse with MESHJOIN

A small data warehouse for a retail chain that sells online and in four physical stores. Online
sales are streamed in as they happen, store sales arrive in hourly batches, and both are joined with
customer and product data before they're loaded into a MySQL star schema.

The join is MESHJOIN (Polyzotis et al., 2008), written from scratch in Python. It reads the master
data from disk one page at a time and matches each page against every transaction currently in
memory, so there's no database lookup per transaction.

I built this for the Data Warehousing and Business Intelligence course at FAST-NUCES.

## How it works

Three threads run at the same time:

- `OnlineThread` streams online sales at a set speed (80 per second in peak, 10 in non-peak).
- `PeriodicThread` releases one of 48 groups of store sales every simulated hour.
- `MeshJoinThread` joins the transactions with the master data and loads them into the warehouse.

The stream buffer holds 1,000 transactions. An hourly group has about 2,500, so in peak time the
store sales that don't fit are written to a table on disk. They're read back and loaded in non-peak
time. Online sales always go first and are never moved to disk.

## Schema

![Star schema](docs/star_schema.png)

Each row in `fact_sales` is one product in one cart. `processing_mode` records how the row got there:
`Live`, `Hourly` or `Shed`.

## Results

Full run on the UCI Online Retail dataset, with one hour simulated as 60 seconds:

| | Transactions |
|---|---|
| Raw rows | 541,909 |
| After cleaning | 397,884 |
| Loaded live | 278,740 |
| Loaded hourly | 46,945 |
| Moved to disk, loaded later | 72,199 |
| Lost or unmatched | 0 |

`sql/queries.sql` has 20 analysis queries, including monthly growth by category, products bought
together and revenue spikes. The largest spike turned out to be a single order for 74,215 jars that
was cancelled 16 minutes later. Cleaning removes the cancellation row but keeps the original order,
so it still counts as revenue.

## Running it

You need Python 3.11 or newer and MySQL 8. Download `Online Retail.xlsx` from the
[UCI repository](https://archive.ics.uci.edu/dataset/352/online+retail) and put it in `data/`.

```bash
pip install -r requirements.txt
mysql -u <user> -p -e "CREATE DATABASE retail_dw"
python src/main.py
```

The program asks for the database login, creates the tables, prepares the data and starts loading.
It drops and recreates its own tables on every start.

While it runs you can type:

| Command | What it does |
|---|---|
| `status` | show the buffer, the join state and the row counts |
| `peak`, `non-peak` | change speed, e.g. `peak 120` |
| `online`, `periodic`, `both` | choose which sales to process |
| `quit` | stop and write a summary |

A full run takes a bit over an hour. For a quicker one, use
`python src/main.py --peak-tps 2000 --hour-seconds 5`. When all live and hourly data is loaded, type
`non-peak` to process the rows waiting on disk.

Then run the queries:

```bash
mysql -u <user> -p retail_dw < sql/queries.sql
```

## Limits

- The dataset has no gender, age, product category, supplier or store. Those values are generated
  from a hash of the ids, so results that use them show how the queries work and say nothing about
  real customers.
- Every transaction waits for a full pass over the master data before it's loaded, even when its
  match was on the first page.
- Buffer, chunk and page sizes are fixed in `src/config.py`.

## Data

Chen, D., Sain, S. L., and Guo, K. *Online Retail*. UCI Machine Learning Repository.
https://archive.ics.uci.edu/dataset/352/online+retail
