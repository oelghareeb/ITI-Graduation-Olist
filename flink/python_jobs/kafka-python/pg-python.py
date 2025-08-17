import csv
import time
import psycopg2

CSV_FILE = "olist_order_payments_dataset.csv"

DB_CONF = {
    "host": "postgres-project", # change the name to be localhost with the actual port mapped in the docker 
    "port": 5432, # change the port based on the inside or outside
    "dbname": "postgres",
    "user": "postgres",
    "password": "postgres"
}

def insert_into_pg():
    conn = psycopg2.connect(**DB_CONF)
    conn.autocommit = False
    cur = conn.cursor()

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cur.execute("""
                INSERT INTO order_payments (
                    order_id, payment_sequential, payment_type,
                    payment_installments, payment_value
                )
                VALUES (%s, %s, %s, %s, %s)
            """, (
                row['order_id'],
                int(row['payment_sequential']),
                row['payment_type'],
                int(row['payment_installments']),
                float(row['payment_value'])
            ))
            conn.commit()
            print(f"Inserted: {row['order_id']}")
            time.sleep(2) 

    cur.close()
    conn.close()

if __name__ == "__main__":
    insert_into_pg()