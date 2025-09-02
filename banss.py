import matplotlib.pyplot as plt
import psycopg2
from pymongo import MongoClient
import time
import random
import string

# ====== Cấu hình PostgreSQL ======
PG_HOST = "localhost"
PG_DB = "testdb"
PG_USER = "postgres"
PG_PASSWORD = "2004"
PG_PORT = "5432"

# ====== Cấu hình MongoDB ======
MONGO_URI = "mongodb+srv://Horizon:YmMnKUhPgNM2XVgx@cluster0.ukqflj0.mongodb.net/test_db?retryWrites=true&w=majority&appName=Cluster0"
MONGO_DB = "test_db"

# ====== Hàm hỗ trợ ======
def get_pg_connection():
    return psycopg2.connect(
        host=PG_HOST,
        database=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        port=PG_PORT
    )

def random_product():
    return {
        "name": ''.join(random.choices(string.ascii_letters, k=10)),
        "price": round(random.uniform(10, 1000), 2),
        "category": random.choice(["A", "B", "C", "D"])
    }

# ====== Thực nghiệm đo hiệu năng ======
def benchmark(num_products=1000):
    results = {"MongoDB": {}, "PostgreSQL": {}}

    # PostgreSQL
    pg_conn = get_pg_connection()
    pg_cur = pg_conn.cursor()
    pg_cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY,
            name TEXT,
            price NUMERIC,
            category TEXT
        )
    """)
    pg_conn.commit()

    # Insert PostgreSQL
    products_pg = [random_product() for _ in range(num_products)]
    start = time.time()
    pg_cur.executemany(
        "INSERT INTO products (name, price, category) VALUES (%s, %s, %s)",
        [(p["name"], p["price"], p["category"]) for p in products_pg]
    )
    pg_conn.commit()
    results["PostgreSQL"]["insert"] = time.time() - start

    # Read PostgreSQL
    start = time.time()
    pg_cur.execute("SELECT * FROM products LIMIT %s", (num_products,))
    pg_cur.fetchall()
    results["PostgreSQL"]["read"] = time.time() - start

    # MongoDB
    mongo_client = MongoClient(MONGO_URI)
    mongo_db = mongo_client[MONGO_DB]

    # Insert MongoDB
    products_mongo = [random_product() for _ in range(num_products)]
    start = time.time()
    mongo_db.products.insert_many(products_mongo)
    results["MongoDB"]["insert"] = time.time() - start

    # Read MongoDB
    start = time.time()
    list(mongo_db.products.find().limit(num_products))
    results["MongoDB"]["read"] = time.time() - start

    # Đóng kết nối
    pg_cur.close()
    pg_conn.close()
    mongo_client.close()

    return results

# ====== Vẽ biểu đồ ======
def plot_results(results, num_products=1000):
    labels = ["Insert", "Read"]
    mongodb_times = [results["MongoDB"]["insert"], results["MongoDB"]["read"]]
    postgres_times = [results["PostgreSQL"]["insert"], results["PostgreSQL"]["read"]]

    x = range(len(labels))
    width = 0.35

    fig, ax = plt.subplots()
    ax.bar([i - width/2 for i in x], mongodb_times, width, label="MongoDB")
    ax.bar([i + width/2 for i in x], postgres_times, width, label="PostgreSQL")

    ax.set_ylabel("Thời gian (s)")
    ax.set_title(f"So sánh hiệu năng MongoDB vs PostgreSQL ({num_products} sản phẩm)")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels)
    ax.legend()

    plt.show()

# ====== Main ======
if __name__ == "__main__":
    num_products = 1000
    results = benchmark(num_products)
    print("Kết quả:", results)
    plot_results(results, num_products)
