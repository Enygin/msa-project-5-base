import csv
import os

import psycopg2


DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "logistics")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
TABLE = os.getenv("EXPORT_TABLE", "shipments")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "/export")


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    output_file = os.path.join(OUTPUT_DIR, f"{TABLE}.csv")

    conn = psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
        user=DB_USER, password=DB_PASSWORD
    )
    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {TABLE}")
            columns = [desc[0] for desc in cur.description]
            rows = cur.fetchall()

        with open(output_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(columns)
            writer.writerows(rows)

        print(f"Exported {len(rows)} rows from {TABLE} to {output_file}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
