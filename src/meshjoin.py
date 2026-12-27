import math
import threading
import time
from collections import defaultdict, deque
from datetime import datetime

import config as C
from db import connect
from dw_loader import DWLoader
from runtime import Transaction


class Chunk:
    def __init__(self, txns):
        self.txns = txns
        self.customer_pages_seen = 0
        self.product_pages_seen = 0


# hash table H
class HashTable:

    def __init__(self):
        self.by_customer = defaultdict(deque)
        self.by_product = defaultdict(deque)
        self.size = 0

    def add(self, chunk):
        for t in chunk.txns:
            self.by_customer[t.customer_id].append(t)
            self.by_product[t.product_id].append(t)
        self.size += len(chunk.txns)

    def remove(self, chunk):
        for t in chunk.txns:
            for index, key in ((self.by_customer, t.customer_id),
                               (self.by_product, t.product_id)):
                bucket = index[key]
                bucket.popleft()
                if not bucket:
                    del index[key]
        self.size -= len(chunk.txns)


# master data on disk
class MasterData:

    def __init__(self, conn, table, columns):
        self.conn, self.table, self.columns = conn, table, columns
        cur = conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {table}")
        self.tuples = cur.fetchone()[0]
        cur.close()
        self.partitions = math.ceil(self.tuples / C.PARTITION_SIZE)
        self.next_page = 0

    # next page, cyclic
    def read_next_partition(self):
        page = self.next_page
        start = page * C.PARTITION_SIZE + 1
        cur = self.conn.cursor()
        cur.execute(f"SELECT {self.columns} FROM {self.table} "
                    f"WHERE md_row BETWEEN %s AND %s ORDER BY md_row",
                    (start, start + C.PARTITION_SIZE - 1))
        rows = cur.fetchall()
        cur.close()
        self.next_page = (page + 1) % self.partitions
        return page, rows


class MeshJoinThread(threading.Thread):
    def __init__(self, creds, buffer, control, stats):
        super().__init__(name="MeshJoinThread", daemon=True)
        self.creds = creds
        self.buffer = buffer
        self.control = control
        self.stats = stats
        self.all_done_reported = False
        self.shed_hint_given = False

    # peak: shed, non-peak: read back
    def load_shedding(self, cur):
        if self.control.peak:
            self.buffer.admit_waiting()
            victims = self.buffer.take_waiting()
            if self.buffer.online_blocked:
                victims += self.buffer.take_periodic_tail(C.CHUNK_SIZE)
            if victims:
                now = datetime.now()
                cur.executemany(
                    "INSERT INTO shed_table (transaction_id, customer_id, product_id, "
                    "quantity, unit_price, event_time, sales_mode, shed_time) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                    [(t.transaction_id, t.customer_id, t.product_id, t.quantity,
                      t.unit_price, t.event_time, t.sales_mode, now) for t in victims])
                self.conn.commit()
                self.stats.shed_in_peak += len(victims)
                self.stats.shed_on_disk += len(victims)
                print(f"\n[MeshJoinThread] load shedding (peak): {len(victims):,} periodic "
                      f"transactions moved to the shed table "
                      f"(on disk now {self.stats.shed_on_disk:,}).")
            return

        # non-peak
        self.buffer.admit_waiting()
        n_online, n_periodic, n_shed, n_waiting = self.buffer.snapshot()
        room = self.buffer.room()
        idle = n_online < C.CHUNK_SIZE and n_waiting == 0
        if self.stats.shed_on_disk and idle and room > 0:
            cur.execute("SELECT shed_id, transaction_id, customer_id, product_id, quantity, "
                        "unit_price, event_time, sales_mode FROM shed_table "
                        "ORDER BY shed_id LIMIT %s", (room,))
            rows = cur.fetchall()
            if rows:
                cur.execute("DELETE FROM shed_table WHERE shed_id <= %s", (rows[-1][0],))
                self.conn.commit()
                self.buffer.add_shed([Transaction(r[1], r[2], r[3], r[4], r[5], r[6], r[7],
                                                  "Shed") for r in rows])
                self.stats.replayed_in_non_peak += len(rows)
                self.stats.shed_on_disk -= len(rows)

    def run(self):
        conn = self.conn = connect(self.creds)
        cur = conn.cursor()
        loader = DWLoader(conn)
        customers = MasterData(conn, "customer_master_data",
                               "customer_id, gender, age_group, occupation, city_category, "
                               "stay_in_current_city_years, marital_status")
        products = MasterData(conn, "product_master_data",
                              "product_id, product_name, product_category, "
                              "supplier_id, supplier_name")
        print(f"[MeshJoinThread] Master Data R: customer {customers.tuples:,} tuples = "
              f"{customers.partitions} partitions, product {products.tuples:,} tuples = "
              f"{products.partitions} partitions (partition size {C.PARTITION_SIZE}).")

        H = HashTable()
        queue = deque()
        last_report = time.monotonic()

        while not self.control.stop.is_set():
            self.load_shedding(cur)

            # step 1: new chunk
            chunk_txns = self.buffer.take_chunk(C.CHUNK_SIZE)
            if not chunk_txns and not queue:
                self.check_finished()
                time.sleep(0.1)
                continue

            # step 2: read pages
            c_page, disk_buffer_customer = customers.read_next_partition()
            p_page, disk_buffer_product = products.read_next_partition()

            if chunk_txns:
                chunk = Chunk(chunk_txns)
                H.add(chunk)
                queue.append(chunk)

            # step 3: probe H
            for row in disk_buffer_customer:
                for t in H.by_customer.get(row[0], ()):
                    t.customer = row
            for row in disk_buffer_product:
                for t in H.by_product.get(row[0], ()):
                    t.product = row
            for ch in queue:
                ch.customer_pages_seen += 1
                ch.product_pages_seen += 1

            # step 4: expire oldest chunk
            while queue and queue[0].customer_pages_seen >= customers.partitions \
                    and queue[0].product_pages_seen >= products.partitions:
                done = queue.popleft()
                H.remove(done)
                ready = [t for t in done.txns if t.customer and t.product]
                self.stats.unmatched += len(done.txns) - len(ready)
                loader.load(ready)
                for t in ready:
                    self.stats.loaded[t.processing_mode] += 1

            self.stats.iterations += 1
            self.stats.in_h = H.size
            self.stats.queue_len = len(queue)

            # progress
            if time.monotonic() - last_report >= 10:
                last_report = time.monotonic()
                print(f"\n[MeshJoinThread] iteration {self.stats.iterations:,} | "
                      f"Stream buffer {self.buffer.count()} | Hash table H {H.size:,} | "
                      f"Queue {len(queue)} chunks | Disk buffer: customer p{c_page + 1}/"
                      f"{customers.partitions}, product p{p_page + 1}/{products.partitions} | "
                      f"loaded to DW {sum(self.stats.loaded.values()):,}")

        conn.close()

    def check_finished(self):
        s = self.stats
        if not (s.online_done and s.groups_released == C.PERIODIC_GROUPS):
            return
        if self.buffer.snapshot()[3]:
            return
        if s.shed_on_disk:
            if self.control.peak and not self.shed_hint_given:
                self.shed_hint_given = True
                print(f"\n[MeshJoinThread] all live and hourly data is in the DW; "
                      f"{s.shed_on_disk:,} shed transactions wait on disk. "
                      f"Type 'non-peak' to process them.")
            return
        if not self.all_done_reported:
            self.all_done_reported = True
            print(f"\n[MeshJoinThread] ALL transactions are in the DW "
                  f"({sum(s.loaded.values()):,} fact rows). Type 'status' or 'quit'.")
