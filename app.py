from flask import Flask, render_template, request, redirect
import psycopg2
from psycopg2 import OperationalError
from psycopg2.extras import execute_values
from pymongo import MongoClient, InsertOne, WriteConcern
import random
import string
import time

app = Flask(__name__)

# ---------------- CẤU HÌNH ----------------
PG_HOST = "localhost"
PG_DB = "testdb"
PG_USER = "postgres"
PG_PASSWORD = "2004"
PG_PORT = "5432"

MONGO_URI = "mongodb+srv://Horizon:YmMnKUhPgNM2XVgx@cluster0.ukqflj0.mongodb.net/test_db?retryWrites=true&w=majority&appName=Cluster0"
MONGO_DB = "test_db"

# ---------------- KẾT NỐI POSTGRES ----------------
pg_conn, pg_cur = None, None
try:
    pg_conn = psycopg2.connect(
        dbname=PG_DB,
        user=PG_USER,
        password=PG_PASSWORD,
        host=PG_HOST,
        port=PG_PORT
    )
    pg_cur = pg_conn.cursor()
    pg_cur.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100),
            price FLOAT,
            category VARCHAR(50)
        )
    """)
    pg_conn.commit()
except OperationalError as e:
    print(f"[ERROR] PostgreSQL connection: {e}")

# ---------------- KẾT NỐI MONGODB ----------------
mongo_client, mongo_db = None, None
try:
    mongo_client = MongoClient(MONGO_URI)
    mongo_db = mongo_client[MONGO_DB]
except Exception as e:
    print(f"[ERROR] MongoDB connection: {e}")

# ---------------- HÀM HỖ TRỢ ----------------
def random_string(length=10):
    return ''.join(random.choices(string.ascii_letters, k=length))

def random_product():
    return {
        "name": random_string(10),
        "price": round(random.uniform(1, 100), 2),
        "category": random.choice(["A", "B", "C", "D"])
    }

# ---------------- ROUTE GIAO DIỆN ----------------
@app.route("/", methods=["GET"])
def index():
    return render_template("index.html", results=None, message_type=None, optimized=False)

# ---------------- ROUTE XỬ LÝ ----------------
@app.route("/action", methods=["POST"])
def action():
    if pg_conn is None or pg_cur is None or mongo_db is None:
        return render_template("index.html", results=None, error="Không kết nối được database.", optimized=False)

    action = request.form.get("action")
    num_products_raw = request.form.get("num_products", "1000").strip()

    try:
        num_products = int(num_products_raw)
        if num_products <= 0:
            num_products = 1000
    except:
        num_products = 1000

    results = {"num_products": num_products, "postgres": {}, "mongo": {}}
    optimized, message_type = False, None

    try:
        # ---------------- THÊM 1000 SẢN PHẨM ----------------
        if action == "add_1000":
            products_pg = [random_product() for _ in range(1000)]
            products_mongo = [random_product() for _ in range(1000)]

            # PostgreSQL insert
            start = time.time()
            execute_values(pg_cur,
                "INSERT INTO products (name, price, category) VALUES %s",
                [(p["name"], p["price"], p["category"]) for p in products_pg]
            )
            pg_conn.commit()
            results["postgres"]["insert_time"] = time.time() - start

            # MongoDB insert
            start = time.time()
            mongo_db.products.insert_many(products_mongo, ordered=False, bypass_document_validation=True)
            results["mongo"]["insert_time"] = time.time() - start

            # Đếm sản phẩm
            pg_cur.execute("SELECT COUNT(*) FROM products")
            results["postgres"]["count"] = pg_cur.fetchone()[0]
            results["mongo"]["count"] = mongo_db.products.count_documents({})
            message_type = "insert"

        # ---------------- RUN TEST ----------------
        elif action == "run_test":
            products_pg = [random_product() for _ in range(num_products)]
            products_mongo = [random_product() for _ in range(num_products)]

            # PostgreSQL insert
            start = time.time()
            execute_values(pg_cur,
                "INSERT INTO products (name, price, category) VALUES %s",
                [(p["name"], p["price"], p["category"]) for p in products_pg]
            )
            pg_conn.commit()
            results["postgres"]["insert_time"] = time.time() - start

            # PostgreSQL query
            start = time.time()
            pg_cur.execute("SELECT * FROM products WHERE price > 50 LIMIT %s", (num_products,))
            pg_cur.fetchall()
            results["postgres"]["query_time"] = time.time() - start
            pg_cur.execute("SELECT COUNT(*) FROM products")
            results["postgres"]["count"] = pg_cur.fetchone()[0]

            # MongoDB insert
            start = time.time()
            mongo_db.products.insert_many(products_mongo, ordered=False, bypass_document_validation=True)
            results["mongo"]["insert_time"] = time.time() - start

            # MongoDB query
            start = time.time()
            list(mongo_db.products.find({"price": {"$gt": 50}}).limit(num_products))
            results["mongo"]["query_time"] = time.time() - start
            results["mongo"]["count"] = mongo_db.products.count_documents({})
            message_type = "run_test"

        # ---------------- TỐI ƯU HÓA ----------------
        elif action == "optimize_step_2":
            pg_cur.execute("DELETE FROM products")
            pg_conn.commit()
            mongo_db.products.delete_many({})

            # Index PostgreSQL
            pg_cur.execute("CREATE INDEX IF NOT EXISTS idx_category ON products(category)")
            pg_cur.execute("CREATE INDEX IF NOT EXISTS idx_price ON products(price)")
            pg_cur.execute("ANALYZE products")
            pg_conn.commit()

            # Index MongoDB
            mongo_db.products.create_index("category")
            mongo_db.products.create_index("price")

            results["postgres"]["message"] = "Đã xóa dữ liệu + tạo index + ANALYZE."
            results["mongo"]["message"] = "Đã xóa dữ liệu + tạo index."
            message_type = "optimize_step_2"
            optimized = True

        # ---------------- TEST SAU TỐI ƯU ----------------
        elif action == "optimized_test":
            products_pg = [random_product() for _ in range(num_products)]
            products_mongo = [random_product() for _ in range(num_products)]

            # PostgreSQL insert
            start = time.time()
            execute_values(pg_cur,
                "INSERT INTO products (name, price, category) VALUES %s",
                [(p["name"], p["price"], p["category"]) for p in products_pg]
            )
            pg_conn.commit()
            results["postgres"]["insert_time_optimized"] = time.time() - start

            # PostgreSQL query
            start = time.time()
            pg_cur.execute("SELECT * FROM products WHERE price > 50 LIMIT %s", (num_products,))
            pg_cur.fetchall()
            results["postgres"]["query_time_optimized"] = time.time() - start
            pg_cur.execute("SELECT COUNT(*) FROM products")
            results["postgres"]["count_optimized"] = pg_cur.fetchone()[0]

            # MongoDB insert tối ưu
            mongo_db.products.drop_indexes()
            fast_collection = mongo_db.products.with_options(
                write_concern=WriteConcern(w=0, j=False)  # tắt xác nhận & journal để tăng tốc
            )
            start = time.time()
            requests = [InsertOne(p) for p in products_mongo]
            fast_collection.bulk_write(requests, ordered=False)
            results["mongo"]["insert_time_optimized"] = time.time() - start

            # Tạo lại index sau khi insert
            mongo_db.products.create_index("category")
            mongo_db.products.create_index("price")

            # MongoDB query ép index
            start = time.time()
            list(mongo_db.products.find({"price": {"$gt": 50}})
                                  .hint("price_1")
                                  .limit(num_products))
            results["mongo"]["query_time_optimized"] = time.time() - start
            results["mongo"]["count_optimized"] = mongo_db.products.count_documents({})

            message_type = "optimized_test"
            optimized = True

    except Exception as e:
        results["postgres"]["error"] = str(e)
        results["mongo"]["error"] = str(e)

    return render_template("index.html", results=results, message_type=message_type, optimized=optimized)

# ---------------- DELETE ALL ----------------
@app.route("/delete-products", methods=["POST"])
def delete_products():
    if pg_cur is not None and pg_conn is not None and mongo_db is not None:
        try:
            pg_cur.execute("DELETE FROM products")
            pg_conn.commit()
            mongo_db.products.delete_many({})
        except Exception as e:
            print(f"[ERROR] Delete: {e}")
    return redirect("/")

# ---------------- RUN APP ----------------
if __name__ == "__main__":
    app.run(debug=True)
