import argparse
import getpass
import os
import sys
import time

import config as C
from db import connect, run_sql_file
from feeders import OnlineThread, PeriodicThread
from meshjoin import MeshJoinThread
from prepare_data import prepare
from runtime import Control, Stats, StreamBuffer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CREATE_DW_SQL = os.path.join(ROOT, "sql", "create_dw.sql")
WORKING_SQL = os.path.join(ROOT, "sql", "working_tables.sql")
DEFAULT_SOURCE = os.path.join(ROOT, "data", "Online Retail.xlsx")
DEFAULT_ONLINE = os.path.join(ROOT, "data", "online_sales_stream.csv")


def ask(label, default=None):
    text = input(f"{label}" + (f" [{default}]" if default else "") + ": ").strip()
    return text or default


def read_args():
    p = argparse.ArgumentParser(description="MESHJOIN retail data warehouse")
    p.add_argument("--peak-tps", type=int, default=C.PEAK_TPS)
    p.add_argument("--non-peak-tps", type=int, default=C.NON_PEAK_TPS)
    p.add_argument("--hour-seconds", type=float, default=C.HOUR_SECONDS)
    p.add_argument("--start-mode", choices=["peak", "non-peak"], default="peak")
    return p.parse_args()


def print_status(control, buffer, stats):
    n_on, n_per, n_shed, n_wait = buffer.snapshot()
    loaded = stats.loaded
    print(f"  mode            : {control.mode_text()}")
    print(f"  speed           : {control.speed} transactions/s "
          f"(peak {control.peak_tps}, non-peak {control.non_peak_tps})")
    print(f"  stream buffer   : {n_on + n_per + n_shed} / {buffer.limit} "
          f"(online {n_on}, periodic {n_per}, shed {n_shed}; periodic waiting {n_wait})")
    print(f"  hash table H    : {stats.in_h:,} transactions in {stats.queue_len} chunks")
    print(f"  shed table      : {stats.shed_on_disk:,} transactions still on disk")
    print(f"  online streamed : {stats.online_read:,}  (file finished: {stats.online_done})")
    print(f"  periodic groups : {stats.groups_released} / {C.PERIODIC_GROUPS} released")
    print(f"  loaded into DW  : {sum(loaded.values()):,}  (Live {loaded['Live']:,}, "
          f"Hourly {loaded['Hourly']:,}, Shed {loaded['Shed']:,}; "
          f"unmatched {stats.unmatched})")
    print(f"  shed counts     : {stats.shed_in_peak:,} shed in peak, "
          f"{stats.replayed_in_non_peak:,} processed back in non-peak")


def set_speed(control, words, peak):
    if len(words) > 1:
        try:
            value = int(words[1])
            if value <= 0:
                raise ValueError
        except ValueError:
            print("  speed must be a positive whole number")
            return
        if peak:
            control.peak_tps = value
        else:
            control.non_peak_tps = value
    control.peak = peak


def write_summary(prep, control, stats, path):
    loaded = stats.loaded
    lines = [
        "Run summary",
        f"finished at            : {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"rows before cleaning   : {prep['rows_before']}",
        f"rows after cleaning    : {prep['rows_after']}",
        f"online / periodic rows : {prep['online_rows']} / {prep['periodic_rows']}",
        f"customers / products   : {prep['customers']} / {prep['products']}",
        f"periodic group sizes   : smallest {prep['group_min']}, largest {prep['group_max']}",
        f"speeds (peak/non-peak) : {control.peak_tps} / {control.non_peak_tps} tps",
        f"seconds per hour       : {control.hour_seconds}",
        f"MESHJOIN iterations    : {stats.iterations}",
        f"loaded into DW         : {sum(loaded.values())} (Live {loaded['Live']}, "
        f"Hourly {loaded['Hourly']}, Shed {loaded['Shed']})",
        f"unmatched              : {stats.unmatched}",
        f"shed in peak           : {stats.shed_in_peak}",
        f"processed from shed in non-peak : {stats.replayed_in_non_peak}",
        f"still on shed disk     : {stats.shed_on_disk}",
    ]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    args = read_args()

    print("=== Retail DW with MESHJOIN ===")
    print("Database connection (the password is never stored in the code):")
    # credentials
    creds = {
        "host": ask("  host", "127.0.0.1"),
        "port": int(ask("  port", "3306")),
        "database": ask("  database name", "retail_dw"),
        "user": ask("  user name"),
        "password": getpass.getpass("  password: "),
    }
    source_path = ask("Path of the raw Online Retail.xlsx", DEFAULT_SOURCE)
    online_path = ask("Path of the online file", DEFAULT_ONLINE)

    control = Control(args.peak_tps, args.non_peak_tps, args.hour_seconds,
                      start_peak=(args.start_mode == "peak"))
    print("\nRun settings")
    print(f"  stream arrival mode : {'peak' if control.peak else 'non-peak'}")
    print(f"  peak speed          : {control.peak_tps} transactions/s")
    print(f"  non-peak speed      : {control.non_peak_tps} transactions/s")
    print(f"  one hour            : {control.hour_seconds:g} seconds of real time")
    print(f"  stream-buffer limit : {C.STREAM_BUFFER_LIMIT} transactions")
    print(f"  partition size      : {C.PARTITION_SIZE} tuples, chunk w = {C.CHUNK_SIZE}")

    conn = connect(creds)
    print("\n[Step 1] Creating the DW and the working tables")
    # fresh DW every run
    run_sql_file(conn, CREATE_DW_SQL)
    run_sql_file(conn, WORKING_SQL)
    print("  done (old tables and the view STORE_QUARTERLY_SALES dropped first).")

    prep = prepare(conn, source_path, online_path)
    conn.close()

    print("\n[Step 3] Starting OnlineThread, PeriodicThread and MeshJoinThread")
    buffer, stats = StreamBuffer(), Stats()
    # start threads
    threads = [MeshJoinThread(creds, buffer, control, stats),
               OnlineThread(online_path, buffer, control, stats),
               PeriodicThread(creds, buffer, control, stats)]
    for t in threads:
        t.start()
        time.sleep(0.5)

    print("\nCommands: online | periodic | both | peak [tps] | non-peak [tps] | status | quit")
    # commands
    while True:
        try:
            line = input("> ").strip().lower()
        except EOFError:
            line = "quit"
        words = line.split()
        if not words:
            continue
        cmd = words[0]
        if cmd in ("online", "periodic", "both"):
            control.form = cmd
            print(f"  form set to {cmd}")
        elif cmd == "peak":
            set_speed(control, words, peak=True)
            print(f"  peak: {control.peak_tps} tps, shedding periodic data allowed")
        elif cmd in ("non-peak", "nonpeak"):
            set_speed(control, words, peak=False)
            print(f"  non-peak: {control.non_peak_tps} tps, processing shed data allowed")
        elif cmd == "status":
            print_status(control, buffer, stats)
        elif cmd == "quit":
            break
        else:
            print("  unknown command")

    print("Stopping the threads ...")
    control.stop.set()
    for t in threads:
        t.join(timeout=10)
    print_status(control, buffer, stats)
    summary = os.path.join(ROOT, "last_run_summary.txt")
    write_summary(prep, control, stats, summary)
    print(f"Summary written to {summary}. Bye.")


if __name__ == "__main__":
    sys.exit(main())
