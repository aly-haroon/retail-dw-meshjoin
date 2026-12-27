import threading
from collections import deque

import config as C


# one stream row
class Transaction:
    __slots__ = ("transaction_id", "customer_id", "product_id", "quantity",
                 "unit_price", "event_time", "sales_mode", "processing_mode",
                 "customer", "product")

    def __init__(self, transaction_id, customer_id, product_id, quantity,
                 unit_price, event_time, sales_mode, processing_mode):
        self.transaction_id = transaction_id
        self.customer_id = customer_id
        self.product_id = product_id
        self.quantity = quantity
        self.unit_price = unit_price
        self.event_time = event_time
        self.sales_mode = sales_mode
        self.processing_mode = processing_mode
        self.customer = None
        self.product = None


# mode and speed
class Control:

    def __init__(self, peak_tps, non_peak_tps, hour_seconds, start_peak):
        self.form = "both"
        self.peak = start_peak
        self.peak_tps = peak_tps
        self.non_peak_tps = non_peak_tps
        self.hour_seconds = hour_seconds
        self.stop = threading.Event()

    @property
    def speed(self):
        return self.peak_tps if self.peak else self.non_peak_tps

    def mode_text(self):
        return f"{self.form} / {'peak' if self.peak else 'non-peak'}"


# counters
class Stats:
    def __init__(self):
        self.online_read = 0
        self.online_done = False
        self.groups_released = 0
        self.periodic_extracted = 0
        self.iterations = 0
        self.loaded = {"Live": 0, "Hourly": 0, "Shed": 0}
        self.unmatched = 0
        self.shed_in_peak = 0
        self.replayed_in_non_peak = 0
        self.shed_on_disk = 0
        self.in_h = 0
        self.queue_len = 0


# stream buffer (max 1000)
class StreamBuffer:

    def __init__(self, limit=C.STREAM_BUFFER_LIMIT):
        self.limit = limit
        self.online = deque()
        self.periodic = deque()
        self.shed = deque()
        self.waiting = deque()
        self.online_blocked = False
        self.cond = threading.Condition()

    def count(self):
        return len(self.online) + len(self.periodic) + len(self.shed)

    def room(self):
        return self.limit - self.count()

    # waits if full
    def put_online(self, txn, stop):
        with self.cond:
            while self.count() >= self.limit and not stop.is_set():
                self.online_blocked = True
                self.cond.wait(0.2)
            self.online_blocked = False
            if not stop.is_set():
                self.online.append(txn)

    def put_periodic_group(self, txns):
        with self.cond:
            for t in txns:
                if self.count() < self.limit and not self.waiting:
                    self.periodic.append(t)
                else:
                    self.waiting.append(t)

    def admit_waiting(self):
        with self.cond:
            while self.waiting and self.count() < self.limit:
                self.periodic.append(self.waiting.popleft())

    def take_waiting(self):
        with self.cond:
            out = list(self.waiting)
            self.waiting.clear()
            return out

    def take_periodic_tail(self, n):
        with self.cond:
            out = []
            while self.periodic and len(out) < n:
                out.append(self.periodic.pop())
            out.reverse()
            return out

    def add_shed(self, txns):
        with self.cond:
            self.shed.extend(txns)

    # next w transactions
    def take_chunk(self, w):
        with self.cond:
            chunk = []
            for lane in (self.online, self.periodic, self.shed):
                while lane and len(chunk) < w:
                    chunk.append(lane.popleft())
            self.cond.notify_all()
            return chunk

    def snapshot(self):
        with self.cond:
            return len(self.online), len(self.periodic), len(self.shed), len(self.waiting)
