from decimal import Decimal

from rules import store_attributes, store_id_for

SEASONS = {12: "Winter", 1: "Winter", 2: "Winter", 3: "Spring", 4: "Spring",
           5: "Spring", 6: "Summer", 7: "Summer", 8: "Summer", 9: "Fall",
           10: "Fall", 11: "Fall"}


# time dimension row
def time_tuple(dt):
    return (
        int(dt.strftime("%Y%m%d%H")),
        dt.date(), dt.hour, dt.day, dt.month, dt.strftime("%B"),
        (dt.month - 1) // 3 + 1, dt.year, dt.strftime("%A"),
        "Weekend" if dt.weekday() >= 5 else "Weekday",
        SEASONS[dt.month],
        "H1" if dt.month <= 6 else "H2",
    )


class DWLoader:
    def __init__(self, conn):
        self.conn = conn
        cur = conn.cursor()
        cur.execute("""CREATE TEMPORARY TABLE tmp_fact_load (
            transaction_id VARCHAR(10), customer_id INT, product_id VARCHAR(20),
            supplier_id VARCHAR(5), store_id INT, time_key INT, quantity INT,
            revenue DECIMAL(14,3), sales_mode VARCHAR(8), processing_mode VARCHAR(8))""")
        conn.commit()
        cur.close()

    # revenue + insert
    def load(self, txns):
        if not txns:
            return 0
        customers, products, suppliers, stores, times, facts = {}, {}, {}, {}, {}, []
        for t in txns:
            cust, prod = t.customer, t.product
            store = store_attributes(store_id_for(t.transaction_id, t.sales_mode))
            tt = time_tuple(t.event_time)
            revenue = Decimal(t.quantity) * Decimal(t.unit_price)

            customers[cust[0]] = cust
            products[prod[0]] = prod[:3]
            suppliers[prod[3]] = (prod[3], prod[4])
            stores[store[0]] = store
            times[tt[0]] = tt
            facts.append((t.transaction_id, cust[0], prod[0], prod[3], store[0], tt[0],
                          t.quantity, revenue, t.sales_mode, t.processing_mode))

        cur = self.conn.cursor()
        cur.executemany(
            "INSERT INTO dim_customer (customer_id, gender, age_group, occupation, "
            "city_category, stay_in_current_city_years, marital_status) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE customer_id = customer_id",
            list(customers.values()))
        cur.executemany(
            "INSERT INTO dim_product (product_id, product_name, product_category) "
            "VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE product_id = product_id",
            list(products.values()))
        cur.executemany(
            "INSERT INTO dim_supplier (supplier_id, supplier_name) VALUES (%s,%s) "
            "ON DUPLICATE KEY UPDATE supplier_id = supplier_id", list(suppliers.values()))
        cur.executemany(
            "INSERT INTO dim_store (store_id, store_name, city) VALUES (%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE store_id = store_id", list(stores.values()))
        cur.executemany(
            "INSERT INTO dim_time VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
            "ON DUPLICATE KEY UPDATE time_key = time_key", list(times.values()))

        cur.executemany("INSERT INTO tmp_fact_load VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        facts)
        cur.execute("""
            INSERT INTO fact_sales (transaction_id, customer_key, product_key, supplier_key,
                                    store_key, time_key, quantity, revenue,
                                    sales_mode, processing_mode)
            SELECT f.transaction_id, c.customer_key, p.product_key, s.supplier_key,
                   st.store_key, f.time_key, f.quantity, f.revenue,
                   f.sales_mode, f.processing_mode
            FROM tmp_fact_load f
            JOIN dim_customer c  ON c.customer_id  = f.customer_id
            JOIN dim_product  p  ON p.product_id   = f.product_id
            JOIN dim_supplier s  ON s.supplier_id  = f.supplier_id
            JOIN dim_store    st ON st.store_id    = f.store_id""")
        inserted = cur.rowcount
        cur.execute("DELETE FROM tmp_fact_load")
        self.conn.commit()
        cur.close()
        return inserted
