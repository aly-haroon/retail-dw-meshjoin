import mysql.connector


def connect(creds):
    return mysql.connector.connect(
        host=creds["host"],
        port=creds["port"],
        database=creds["database"],
        user=creds["user"],
        password=creds["password"],
        autocommit=False,
    )


# run a .sql file
def run_sql_file(conn, path):
    with open(path, encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.strip().startswith("--")]
    statements = [s.strip() for s in "".join(lines).split(";") if s.strip()]
    cur = conn.cursor()
    for stmt in statements:
        cur.execute(stmt)
    conn.commit()
    cur.close()


# bulk insert
def insert_many(conn, sql, rows, batch=5000):
    cur = conn.cursor()
    for i in range(0, len(rows), batch):
        cur.executemany(sql, rows[i:i + batch])
    conn.commit()
    cur.close()
