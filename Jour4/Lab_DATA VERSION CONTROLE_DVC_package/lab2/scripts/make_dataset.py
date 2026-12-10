"""Generate the Lab 2 sales dataset in several versions (v1, v2, v3, v4).

Usage:  python scripts/make_dataset.py v1
Output: data/sales.csv  (UTF-8, LF line endings so hashes are identical on Windows and Linux)
"""
import csv
import sys
from pathlib import Path

HEADER = ["order_id", "customer_id", "product", "category",
          "quantity", "unit_price", "country", "order_date"]

# V1: 10 rows. Order 1010 has a missing quantity (on purpose).
V1 = [
    ["1001", "C01", "Laptop",    "Electronics", "1", "850.00", "Tunisia", "2026-01-05"],
    ["1002", "C02", "Mouse",     "Accessories", "2", "15.50",  "France",  "2026-01-06"],
    ["1003", "C03", "Keyboard",  "Accessories", "1", "45.00",  "Tunisia", "2026-01-07"],
    ["1004", "C04", "Monitor",   "Electronics", "2", "210.00", "Germany", "2026-01-08"],
    ["1005", "C05", "Headset",   "Accessories", "1", "60.00",  "France",  "2026-01-09"],
    ["1006", "C01", "USB Cable", "Accessories", "3", "8.00",   "Tunisia", "2026-01-10"],
    ["1007", "C06", "Tablet",    "Electronics", "1", "320.00", "Italy",   "2026-01-11"],
    ["1008", "C07", "Webcam",    "Accessories", "1", "55.00",  "Germany", "2026-01-12"],
    ["1009", "C02", "Laptop",    "Electronics", "1", "870.00", "France",  "2026-01-13"],
    ["1010", "C08", "Mouse",     "Accessories", "",  "15.50",  "Tunisia", "2026-01-14"],
]

# V2 = V1 + 5 new rows, 2 modified values (1003, 1010), 1 deleted row (1008)
V2_NEW = [
    ["1011", "C09", "Laptop",   "Electronics", "2", "840.00", "Tunisia", "2026-01-15"],
    ["1012", "C03", "Monitor",  "Electronics", "1", "205.00", "Tunisia", "2026-01-16"],
    ["1013", "C10", "Keyboard", "Accessories", "2", "47.50",  "Italy",   "2026-01-17"],
    ["1014", "C05", "Tablet",   "Electronics", "1", "330.00", "France",  "2026-01-18"],
    ["1015", "C11", "Headset",  "Accessories", "1", "62.00",  "Germany", "2026-01-19"],
]

# V3 = V2 + 3 new rows + a new column (total_amount)
V3_NEW = [
    ["1016", "C12", "Laptop",  "Electronics", "1", "880.00", "Italy",   "2026-01-20"],
    ["1017", "C04", "Webcam",  "Accessories", "2", "52.00",  "Germany", "2026-01-21"],
    ["1018", "C13", "Monitor", "Electronics", "3", "199.00", "Tunisia", "2026-01-22"],
]

# V4 = V3 + 2 new rows (used in Task 8 to simulate "new data arrives")
V4_NEW = [
    ["1019", "C14", "Laptop", "Electronics", "2", "860.00", "France", "2026-01-23"],
    ["1020", "C02", "Mouse",  "Accessories", "4", "14.90",  "France", "2026-01-24"],
]


def build(version):
    header = list(HEADER)
    rows = [r[:] for r in V1]
    if version in ("v2", "v3", "v4"):
        for r in rows:
            if r[0] == "1003":
                r[5] = "49.00"      # price correction
            if r[0] == "1010":
                r[4] = "1"          # missing quantity filled in
        rows = [r for r in rows if r[0] != "1008"]   # cancelled order removed
        rows += [r[:] for r in V2_NEW]
    if version in ("v3", "v4"):
        rows += [r[:] for r in V3_NEW]
    if version == "v4":
        rows += [r[:] for r in V4_NEW]
    if version in ("v3", "v4"):
        header.append("total_amount")
        for r in rows:
            r.append(f"{int(r[4]) * float(r[5]):.2f}")
    return header, rows


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("v1", "v2", "v3", "v4"):
        sys.exit("Usage: python scripts/make_dataset.py [v1|v2|v3|v4]")
    header, rows = build(sys.argv[1])
    out = Path("data/sales.csv")
    out.parent.mkdir(exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"Wrote {out} ({len(rows)} rows, {len(header)} columns) - version {sys.argv[1]}")


if __name__ == "__main__":
    main()
