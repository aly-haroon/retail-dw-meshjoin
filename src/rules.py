import hashlib

from config import STORE_LIST


# first 8 hex chars as a number
def md5_number(text):
    digest = hashlib.md5(str(text).encode("utf-8")).hexdigest()
    return int(digest[:8], 16)


def stable(text, n):
    return md5_number(text) % n


# 0-6 online, 7-9 periodic
def sales_mode_for(transaction_id):
    return "Online" if md5_number(transaction_id) % 10 <= 6 else "Periodic"


def store_id_for(transaction_id, sales_mode):
    if sales_mode == "Online":
        return 1
    return 2 + (md5_number(transaction_id) % 4)


def store_attributes(store_id):
    name, city = STORE_LIST[store_id]
    return store_id, name, city
