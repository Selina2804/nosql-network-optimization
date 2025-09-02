from flask import Flask, render_template, request
import psycopg2
from pymongo import MongoClient
import time
import random
import string

app = Flask(__name__)

PG_HOST = "localhost"
PG_DB = "testdb"
PG_USER = "postgres"
PG_PASSWORD = "2004"
PG_PORT = "5432"

MONGO_URI = "mongodb+srv://Horizon:YmMnKUhPgNM2XVgx@cluster0.ukqflj0.mongodb.net/test_db?retryWrites=true&w=majority&appName=Cluster0"
MONGO_DB = "test_db"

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

@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", results=None, message_type=None)

@app.route("/action", methods=["POST"])
def action():
    num_products = int(request.form.get("num_products", 1000))
    action = request.form.get("action")
    results = {"num_products": num_products, "postgres": {}, "mongo": {}}
    message_type = None

    pg_conn = None
    pg_cur = None
    mongo_client = None

    try:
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

        mongo_client = MongoClient(MONGO_URI)
        mongo_db = mongo_client[MONGO_DB]

        if action == "add_1000":
            # Thêm dữ liệu PostgreSQL
            products_pg = [random_product() for _ in range(num_products)]
            start = time.time()
            pg_cur.executemany(
                "INSERT INTO products (name, price, category) VALUES (%s, %s, %s)",
                [(p["name"], p["price"], p["category"]) for p in products_pg]
            )
            pg_conn.commit()
            results["postgres"]["insert_time"] = time.time() - start
            pg_cur.execute("SELECT COUNT(*) FROM products")
            results["postgres"]["count"] = pg_cur.fetchone()[0]

            # Thêm dữ liệu MongoDB
            products_mongo = [random_product() for _ in range(num_products)]
            start = time.time()
            mongo_db.products.insert_many(products_mongo)
            results["mongo"]["insert_time"] = time.time() - start
            results["mongo"]["count"] = mongo_db.products.count_documents({})

            message_type = "insert"

        elif action == "run_test":
            # Đo thời gian insert dữ liệu mới vào PostgreSQL
            products_pg = [random_product() for _ in range(num_products)]
            start = time.time()
            pg_cur.executemany(
                "INSERT INTO products (name, price, category) VALUES (%s, %s, %s)",
                [(p["name"], p["price"], p["category"]) for p in products_pg]
            )
            pg_conn.commit()
            results["postgres"]["insert_time"] = time.time() - start

            # Đo thời gian truy vấn PostgreSQL
            start = time.time()
            pg_cur.execute("SELECT * FROM products LIMIT %s", (num_products,))
            pg_cur.fetchall()
            results["postgres"]["query_time"] = time.time() - start

            pg_cur.execute("SELECT COUNT(*) FROM products")
            results["postgres"]["count"] = pg_cur.fetchone()[0]

            # Đo thời gian insert MongoDB
            products_mongo = [random_product() for _ in range(num_products)]
            start = time.time()
            mongo_db.products.insert_many(products_mongo)
            results["mongo"]["insert_time"] = time.time() - start

            # Đo thời gian truy vấn MongoDB
            start = time.time()
            list(mongo_db.products.find().limit(num_products))
            results["mongo"]["query_time"] = time.time() - start

            results["mongo"]["count"] = mongo_db.products.count_documents({})

            message_type = "run_test"

        else:
            results["error"] = "Action không hợp lệ."
            message_type = None

    except Exception as e:
        results["postgres"]["error"] = str(e)
        results["mongo"]["error"] = str(e)
        message_type = None

    finally:
        if pg_cur:
            pg_cur.close()
        if pg_conn:
            pg_conn.close()
        if mongo_client:
            mongo_client.close()

    return render_template("index.html", results=results, message_type=message_type)

@app.route("/delete-products", methods=["POST"])
def delete_products():
    results = {"postgres": {}, "mongo": {}}
    try:
        pg_conn = get_pg_connection()
        pg_cur = pg_conn.cursor()
        pg_cur.execute("DELETE FROM products")
        pg_conn.commit()
        pg_cur.execute("SELECT COUNT(*) FROM products")
        results["postgres"]["count"] = pg_cur.fetchone()[0]
        pg_cur.close()
        pg_conn.close()
    except Exception as e:
        results["postgres"]["error"] = str(e)

    try:
        mongo_client = MongoClient(MONGO_URI)
        mongo_db = mongo_client[MONGO_DB]
        delete_result = mongo_db.products.delete_many({})
        results["mongo"]["deleted_count"] = delete_result.deleted_count
        results["mongo"]["count"] = mongo_db.products.count_documents({})
        mongo_client.close()
    except Exception as e:
        results["mongo"]["error"] = str(e)

    return render_template("index.html", results=results, message_type=None)


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
