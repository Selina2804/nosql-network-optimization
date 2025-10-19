from flask import Flask, render_template, request, redirect, make_response
from pymongo import MongoClient, InsertOne, WriteConcern
import psycopg2
from psycopg2 import OperationalError
from psycopg2.extras import execute_values

import random
import string
import time
import gzip
import io
import threading

app = Flask(__name__)

# ==========================
# 1. CẤU HÌNH DATABASE
# ==========================

PG_HOST = "localhost"
PG_DB = "testdb"
PG_USER = "postgres"
PG_PASSWORD = "2004"
PG_PORT = "5432"

MONGO_URI = (
    "mongodb+srv://Horizon:YmMnKUhPgNM2XVgx@cluster0.ukqflj0.mongodb.net/test_db"
    "?retryWrites=true&w=majority&appName=Cluster0"
)
MONGO_DB = "test_db"

# ==========================
# 2. KẾT NỐI DATABASE
# ==========================

pg_conn, pg_cur = None, None
mongo_client, mongo_db = None, None

try:
    pg_conn = psycopg2.connect(
        dbname=PG_DB, user=PG_USER, password=PG_PASSWORD, host=PG_HOST, port=PG_PORT
    )
    pg_conn.autocommit = False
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
    print(f"[ERROR] PostgreSQL: {e}")

try:
    mongo_client = MongoClient(MONGO_URI, maxPoolSize=50, wTimeoutMS=1000)
    mongo_db = mongo_client[MONGO_DB]
except Exception as e:
    print(f"[ERROR] MongoDB: {e}")

# ==========================
# 3. CACHE & OBSERVABILITY
# ==========================

# Cache tạm trong RAM
cache = {
    "postgres": {},
    "mongo": {}
}

def get_cache(db, key):
    if key in cache[db]:
        print(f"[CACHE HIT] {db} - {key}")
        return cache[db][key]
    print(f"[CACHE MISS] {db} - {key}")
    return None

def set_cache(db, key, value):
    cache[db][key] = value
    print(f"[CACHE SET] {db} - {key}")

# ==========================
# 4. HÀM HỖ TRỢ
# ==========================

def random_string(length=10):
    return ''.join(random.choices(string.ascii_letters, k=length))

def random_product():
    return {
        "name": random_string(10),
        "price": round(random.uniform(1, 100), 2),
        "category": random.choice(["A", "B", "C", "D"])
    }

def render_gzip(template_name, **context):
    start = time.time()
    html = render_template(template_name, **context)
    elapsed = time.time() - start

    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='w') as gz:
        gz.write(html.encode('utf-8'))

    resp = make_response(buf.getvalue())
    resp.headers['Content-Encoding'] = 'gzip'
    resp.headers['Content-Type'] = 'text/html; charset=utf-8'
    resp.headers['Cache-Control'] = 'no-transform, max-age=0, must-revalidate'

    print(f"[NETWORK] Rendered + Gzipped in {elapsed:.4f}s")
    return resp

# ==========================
# 5. GIAO DIỆN
# ==========================

@app.route("/", methods=["GET"])
def index():
    return render_gzip("index.html", results=None, message_type=None, optimized=False)

# ==========================
# 6. XỬ LÝ FORM
# ==========================

@app.route("/action", methods=["POST"])
def action():
    if pg_conn is None or pg_cur is None or mongo_db is None:
        return render_gzip("index.html", error="Không kết nối được database.", results=None, optimized=False)

    action = request.form.get("action")
    num_products = int(request.form.get("num_products", "1000") or 1000)
    if num_products <= 0:
        num_products = 1000

    results = {"num_products": num_products, "postgres": {}, "mongo": {}}
    optimized, message_type = False, None

    try:
        # ---------------- ADD 1000 ----------------
        if action == "add_1000":
            products_pg = [random_product() for _ in range(1000)]
            products_mongo = [random_product() for _ in range(1000)]

            t0 = time.time()
            execute_values(pg_cur, "INSERT INTO products (name, price, category) VALUES %s",
                           [(p["name"], p["price"], p["category"]) for p in products_pg])
            pg_conn.commit()
            results["postgres"]["insert_time"] = time.time() - t0

            t0 = time.time()
            mongo_db.products.insert_many(products_mongo, ordered=False, bypass_document_validation=True)
            results["mongo"]["insert_time"] = time.time() - t0

            # Cache số lượng
            pg_cur.execute("SELECT COUNT(*) FROM products")
            count_pg = pg_cur.fetchone()[0]
            set_cache("postgres", "count", count_pg)

            count_mongo = mongo_db.products.count_documents({})
            set_cache("mongo", "count", count_mongo)

            results["postgres"]["count"] = count_pg
            results["mongo"]["count"] = count_mongo
            message_type = "insert"

        # ---------------- RUN TEST ----------------
        elif action == "run_test":
            # Kiểm tra cache trước
            cached_pg = get_cache("postgres", f"num_{num_products}")
            cached_mongo = get_cache("mongo", f"num_{num_products}")

            if cached_pg and cached_mongo:
                results["postgres"], results["mongo"] = cached_pg, cached_mongo
                message_type = "run_test_cached"
            else:
                products_pg = [random_product() for _ in range(num_products)]
                products_mongo = [random_product() for _ in range(num_products)]

                t0 = time.time()
                execute_values(pg_cur, "INSERT INTO products (name, price, category) VALUES %s",
                               [(p["name"], p["price"], p["category"]) for p in products_pg])
                pg_conn.commit()
                results["postgres"]["insert_time"] = time.time() - t0

                t0 = time.time()
                pg_cur.execute("SELECT * FROM products WHERE price > 50 LIMIT %s", (num_products,))
                pg_cur.fetchall()
                results["postgres"]["query_time"] = time.time() - t0

                t0 = time.time()
                mongo_db.products.insert_many(products_mongo, ordered=False)
                results["mongo"]["insert_time"] = time.time() - t0

                t0 = time.time()
                list(mongo_db.products.find({"price": {"$gt": 50}}).limit(num_products))
                results["mongo"]["query_time"] = time.time() - t0

                results["postgres"]["count"] = pg_cur.rowcount
                results["mongo"]["count"] = mongo_db.products.count_documents({})

                # Lưu cache
                set_cache("postgres", f"num_{num_products}", results["postgres"])
                set_cache("mongo", f"num_{num_products}", results["mongo"])
                message_type = "run_test"

        # ---------------- TỐI ƯU ----------------
        elif action == "optimize_step_2":
            pg_cur.execute("TRUNCATE products RESTART IDENTITY;")
            pg_conn.commit()
            mongo_db.products.delete_many({})

            pg_cur.execute("CREATE INDEX IF NOT EXISTS idx_price ON products(price)")
            pg_cur.execute("ANALYZE products")
            pg_conn.commit()
            mongo_db.products.create_index("price")

            results["postgres"]["message"] = "Đã tạo index PostgreSQL"
            results["mongo"]["message"] = "Đã tạo index MongoDB"
            message_type = "optimize_step_2"
            optimized = True

        # ---------------- TEST SAU TỐI ƯU ----------------
        elif action == "optimized_test":
            products_pg = [random_product() for _ in range(num_products)]
            products_mongo = [random_product() for _ in range(num_products)]

            def insert_postgres():
                t0 = time.time()
                execute_values(pg_cur, "INSERT INTO products (name, price, category) VALUES %s",
                               [(p["name"], p["price"], p["category"]) for p in products_pg])
                pg_conn.commit()
                results["postgres"]["insert_time_optimized"] = time.time() - t0

            def insert_mongo():
                fast_col = mongo_db.products.with_options(write_concern=WriteConcern(w=0, j=False))
                t0 = time.time()
                fast_col.insert_many(products_mongo, ordered=False)
                results["mongo"]["insert_time_optimized"] = time.time() - t0

            t1 = threading.Thread(target=insert_postgres)
            t2 = threading.Thread(target=insert_mongo)
            t1.start(); t2.start()
            t1.join(); t2.join()

            def query_pg():
                t0 = time.time()
                pg_cur.execute("SELECT * FROM products WHERE price > 50 LIMIT %s", (num_products,))
                pg_cur.fetchall()
                results["postgres"]["query_time_optimized"] = time.time() - t0

            def query_mongo():
                t0 = time.time()
                list(mongo_db.products.find({"price": {"$gt": 50}}).hint("price_1").limit(num_products))
                results["mongo"]["query_time_optimized"] = time.time() - t0

            q1 = threading.Thread(target=query_pg)
            q2 = threading.Thread(target=query_mongo)
            q1.start(); q2.start()
            q1.join(); q2.join()

            results["postgres"]["count_optimized"] = pg_cur.rowcount
            results["mongo"]["count_optimized"] = mongo_db.products.count_documents({})
            message_type = "optimized_test"
            optimized = True

    except Exception as e:
        results["postgres"]["error"] = str(e)
        results["mongo"]["error"] = str(e)

    return render_gzip("index.html", results=results, message_type=message_type, optimized=optimized)

# ==========================
# 7. XÓA SẢN PHẨM
# ==========================

@app.route("/delete-products", methods=["POST"])
def delete_products():
    if pg_cur is not None and pg_conn is not None and not pg_conn.closed and mongo_db is not None:
        try:
            pg_cur.execute("DELETE FROM products")
            pg_conn.commit()
            mongo_db.products.delete_many({})
            # Xóa cache
            cache["postgres"].clear()
            cache["mongo"].clear()
            print("[OK] Đã xóa toàn bộ sản phẩm và cache.")
        except Exception as e:
            print(f"[ERROR] Delete: {e}")
    else:
        print("[WARN] Không thể xóa vì DB chưa kết nối.")
    return redirect("/")


# ==========================
# 8. CHẠY ỨNG DỤNG
# ==========================

if __name__ == "__main__":
    app.run(debug=False, threaded=True, use_reloader=False)
