import os

import pandas as pd

import config as C
from db import insert_many
from rules import sales_mode_for, stable

COLUMN_MAP = {
    "InvoiceNo": "transaction_id",
    "StockCode": "product_id",
    "Description": "product_name",
    "Quantity": "quantity",
    "InvoiceDate": "event_time",
    "UnitPrice": "unit_price",
    "CustomerID": "customer_id",
    "Country": "country",
}

STREAM_COLUMNS = ["transaction_id", "customer_id", "product_id", "quantity",
                  "unit_price", "event_time", "sales_mode"]


# cleaning
def read_and_clean(source_path):
    raw = pd.read_excel(source_path, dtype={"InvoiceNo": str, "StockCode": str})
    df = raw.rename(columns=COLUMN_MAP)
    before = len(df)

    df["transaction_id"] = df["transaction_id"].astype(str).str.strip()
    df["product_id"] = df["product_id"].astype(str).str.strip()

    # the four tests
    keep = ((df["quantity"] > 0)
            & (df["unit_price"] > 0)
            & df["customer_id"].notna()
            & ~df["transaction_id"].str.upper().str.startswith("C"))
    clean = df[keep].copy()

    clean["customer_id"] = clean["customer_id"].astype(int)
    clean["product_name"] = clean["product_name"].fillna("").astype(str).str.strip()

    print(f"  Cleaning: {before:,} transactions before the tests, "
          f"{len(clean):,} after them ({before - len(clean):,} removed).")
    return clean, before


# customer master data
def build_customer_md(clean):
    first_country = clean.groupby("customer_id", sort=True)["country"].first()
    rows = []
    for cid, country in first_country.items():
        t = str(cid)
        rows.append({
            "customer_id": cid,
            "gender": C.GENDERS[stable(t, 2)],
            "age_group": C.AGE_GROUPS[stable(t + "age", 7)],
            "occupation": C.OCCUPATIONS[stable(t + "occ", 10)],
            "city_category": C.CITY_CATEGORIES[stable(t + str(country), 3)],
            "stay_in_current_city_years": C.STAY_YEARS[stable(t + "stay", 5)],
            "marital_status": C.MARITAL_STATUS[stable(t + "mar", 2)],
        })
    return pd.DataFrame(rows)


# product master data
def build_product_md(clean):
    names = clean[["product_id", "product_name"]].copy()
    names["length"] = names["product_name"].str.len()
    names = (names.sort_values("length", ascending=False, kind="stable")
                  .drop_duplicates("product_id")
                  .sort_values("product_id"))
    rows = []
    for pid, name in zip(names["product_id"], names["product_name"]):
        sup_id, sup_name = C.SUPPLIERS[stable(pid, 5)]
        rows.append({
            "product_id": pid,
            "product_name": name if name else "UNKNOWN",
            "product_category": C.PRODUCT_CATEGORIES[stable(pid + "cat", 10)],
            "supplier_id": sup_id,
            "supplier_name": sup_name,
        })
    return pd.DataFrame(rows)


# 48 groups, carts not split
def split_into_groups(periodic, n_groups):
    periodic = periodic.sort_values("event_time", kind="stable").reset_index(drop=True)
    ids = periodic["transaction_id"].to_numpy()
    n = len(periodic)
    cuts = [0]
    for g in range(1, n_groups):
        i = max(round(g * n / n_groups), cuts[-1])
        while 0 < i < n and ids[i] == ids[i - 1]:
            i += 1
        cuts.append(i)
    cuts.append(n)
    hour = [0] * n
    for g in range(n_groups):
        for i in range(cuts[g], cuts[g + 1]):
            hour[i] = g
    periodic["release_hour"] = hour
    sizes = [cuts[g + 1] - cuts[g] for g in range(n_groups)]
    return periodic, sizes


def prepare(conn, source_path, online_path):
    print("\n[Step 2] Preparing the data")
    clean, before = read_and_clean(source_path)

    # sales_mode per cart
    modes = {inv: sales_mode_for(inv) for inv in clean["transaction_id"].unique()}
    clean["sales_mode"] = clean["transaction_id"].map(modes)
    online = clean[clean["sales_mode"] == "Online"]
    periodic = clean[clean["sales_mode"] == "Periodic"]
    print(f"  sales_mode rule: {len(online):,} Online ({len(online) / len(clean):.1%}), "
          f"{len(periodic):,} Periodic ({len(periodic) / len(clean):.1%}).")

    customers = build_customer_md(clean)
    products = build_product_md(clean)

    data_dir = os.path.dirname(os.path.abspath(online_path))
    os.makedirs(data_dir, exist_ok=True)
    customers.to_csv(os.path.join(data_dir, "customer_master_data.csv"), index=False)
    products.to_csv(os.path.join(data_dir, "product_master_data.csv"), index=False)

    insert_many(conn,
                "INSERT INTO customer_master_data VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                [(i + 1, int(r.customer_id), r.gender, r.age_group, r.occupation,
                  r.city_category, r.stay_in_current_city_years, r.marital_status)
                 for i, r in enumerate(customers.itertuples(index=False))])
    insert_many(conn,
                "INSERT INTO product_master_data VALUES (%s,%s,%s,%s,%s,%s)",
                [(i + 1, r.product_id, r.product_name, r.product_category,
                  r.supplier_id, r.supplier_name)
                 for i, r in enumerate(products.itertuples(index=False))])
    print(f"  Master Data loaded: {len(customers):,} customers, {len(products):,} products.")

    stream = online.sort_values("event_time", kind="stable")[STREAM_COLUMNS]
    stream.to_csv(online_path, index=False, date_format="%Y-%m-%d %H:%M:%S")
    print(f"  Online file written: {online_path} ({len(stream):,} transactions).")

    periodic, sizes = split_into_groups(periodic, C.PERIODIC_GROUPS)
    insert_many(conn,
                "INSERT INTO periodic_sales_data (transaction_id, customer_id, product_id, "
                "quantity, unit_price, event_time, sales_mode, release_hour, released) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0)",
                [(r.transaction_id, int(r.customer_id), r.product_id, int(r.quantity),
                  float(r.unit_price), r.event_time.to_pydatetime(), "Periodic",
                  int(r.release_hour))
                 for r in periodic.itertuples(index=False)])
    print(f"  Staging table periodic_sales_data: {len(periodic):,} transactions in "
          f"{C.PERIODIC_GROUPS} groups (smallest {min(sizes):,}, largest {max(sizes):,}).")

    return {
        "rows_before": before,
        "rows_after": len(clean),
        "online_rows": len(online),
        "periodic_rows": len(periodic),
        "customers": len(customers),
        "products": len(products),
        "group_min": min(sizes),
        "group_max": max(sizes),
    }
