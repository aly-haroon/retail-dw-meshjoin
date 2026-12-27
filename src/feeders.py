import csv
import threading
import time
from datetime import datetime
from decimal import Decimal

import config as C
from db import connect
from runtime import Transaction


# reads the online file
class OnlineThread(threading.Thread):

    def __init__(self, online_path, buffer, control, stats):
        super().__init__(name="OnlineThread", daemon=True)
        self.online_path = online_path
        self.buffer = buffer
        self.control = control
        self.stats = stats

    def run(self):
        tick = 0.1
        allowance = 0.0
        with open(self.online_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            while not self.control.stop.is_set():
                if self.control.form == "periodic":
                    time.sleep(tick)
                    continue
                allowance += self.control.speed * tick
                while allowance >= 1 and not self.control.stop.is_set():
                    row = next(reader, None)
                    if row is None:
                        self.stats.online_done = True
                        print("\n[OnlineThread] end of the online file reached "
                              f"({self.stats.online_read:,} transactions streamed).")
                        return
                    self.buffer.put_online(Transaction(
                        row["transaction_id"], int(row["customer_id"]), row["product_id"],
                        int(row["quantity"]), Decimal(row["unit_price"]),
                        datetime.strptime(row["event_time"], "%Y-%m-%d %H:%M:%S"),
                        row["sales_mode"], "Live"), self.control.stop)
                    self.stats.online_read += 1
                    allowance -= 1
                time.sleep(tick)


# hourly groups
class PeriodicThread(threading.Thread):

    def __init__(self, creds, buffer, control, stats):
        super().__init__(name="PeriodicThread", daemon=True)
        self.creds = creds
        self.buffer = buffer
        self.control = control
        self.stats = stats

    def run(self):
        conn = connect(self.creds)
        cur = conn.cursor()
        group = 0
        next_due = time.monotonic()
        while group < C.PERIODIC_GROUPS and not self.control.stop.is_set():
            if time.monotonic() < next_due or self.control.form == "online":
                time.sleep(0.2)
                continue
            cur.execute(
                "SELECT transaction_id, customer_id, product_id, quantity, unit_price, "
                "event_time, sales_mode FROM periodic_sales_data "
                "WHERE release_hour = %s AND released = 0 ORDER BY staging_id", (group,))
            txns = [Transaction(r[0], r[1], r[2], r[3], r[4], r[5], r[6], "Hourly")
                    for r in cur.fetchall()]
            cur.execute("UPDATE periodic_sales_data SET released = 1 "
                        "WHERE release_hour = %s", (group,))
            conn.commit()
            self.buffer.put_periodic_group(txns)
            self.stats.groups_released += 1
            self.stats.periodic_extracted += len(txns)
            print(f"\n[PeriodicThread] hour {group}: extracted group {group} "
                  f"({len(txns):,} transactions) into the stream buffer.")
            group += 1
            next_due = time.monotonic() + self.control.hour_seconds
        if group == C.PERIODIC_GROUPS:
            print(f"\n[PeriodicThread] all {C.PERIODIC_GROUPS} periodic groups released.")
        conn.close()
