"""Generate synthetic fintech data, save CSVs to data/, load into Postgres."""
import math
import os
import random
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from faker import Faker
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Connection

SEED = 42
END_DATE = date(2026, 12, 9)  # fixed, so the same seed gives the same data
DAYS_BACK = 180  # roughly 6 months
N_CUSTOMERS = 1000
N_MERCHANTS = 50
N_TRANSACTIONS = 20000

COUNTRIES = ["PH", "US", "SG", "AU", "CA", "GB"]
WEIGHTS = [85, 4, 4, 3, 2, 2]

# category -> median transaction amount in PHP
CATEGORY_MEDIAN = {"food": 300, "retail": 1500, "travel": 5000, "utilities": 2000}

# Pending is only possible for recent transactions. Real payments settle in days.
PENDING_WINDOW_DAYS = 3
STATUSES_RECENT = ["completed", "failed", "pending"]
STATUS_WEIGHTS_RECENT = [70, 5, 25]
STATUSES_SETTLED = ["completed", "failed"]
STATUS_WEIGHTS_SETTLED = [95, 5]

# Lognormal sigma for activity skew. Higher means a heavier tail.
ACTIVITY_SIGMA = 1.0

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SCHEMA_PATH = ROOT / "sql" / "01_schema.sql"

# One TRUNCATE statement covers every FK-linked table, so the order here is
# only for readability. Children first is the convention.
TRUNCATE_ORDER = ["transactions", "merchants", "customers"]


def generate_customers() -> pd.DataFrame:
    random.seed(SEED)
    Faker.seed(SEED)
    fake = Faker("en_PH")

    rows = [
        {
            "id": customer_id,
            "name": fake.name(),
            "email": fake.unique.email(),
            "signup_date": END_DATE - timedelta(days=random.randint(0, DAYS_BACK)),
            "country": random.choices(COUNTRIES, weights=WEIGHTS, k=1)[0],
        }
        for customer_id in range(1, N_CUSTOMERS + 1)
    ]
    return pd.DataFrame(rows)


def generate_merchants() -> pd.DataFrame:
    rng = random.Random(SEED + 1)  # own generator: independent of call order
    fake = Faker("en_PH")
    fake.seed_instance(SEED + 1)

    categories = list(CATEGORY_MEDIAN)
    rows = [
        {
            "id": merchant_id,
            "name": fake.unique.company(),
            "category": rng.choice(categories),
            "country": rng.choices(COUNTRIES, weights=WEIGHTS, k=1)[0],
        }
        for merchant_id in range(1, N_MERCHANTS + 1)
    ]
    return pd.DataFrame(rows)


def generate_transactions(
    customers_df: pd.DataFrame, merchants_df: pd.DataFrame
) -> pd.DataFrame:
    """Each timestamp falls between the customer's signup date and END_DATE.

    Customers and merchants are picked with heavy-tailed weights, so a few are
    very active or popular and most are not.
    """
    rng = random.Random(SEED + 2)

    customer_ids = customers_df["id"].tolist()
    signups = pd.to_datetime(customers_df["signup_date"]).dt.to_pydatetime().tolist()
    signup_by_customer = dict(zip(customer_ids, signups))

    merchant_ids = merchants_df["id"].tolist()
    category_by_merchant = dict(zip(merchants_df["id"], merchants_df["category"]))

    # One weight per customer/merchant, then a single weighted draw for all rows.
    customer_weights = [rng.lognormvariate(0, ACTIVITY_SIGMA) for _ in customer_ids]
    merchant_weights = [rng.lognormvariate(0, ACTIVITY_SIGMA) for _ in merchant_ids]
    picked_customers = rng.choices(customer_ids, weights=customer_weights, k=N_TRANSACTIONS)
    picked_merchants = rng.choices(merchant_ids, weights=merchant_weights, k=N_TRANSACTIONS)

    end = datetime(END_DATE.year, END_DATE.month, END_DATE.day, 23, 59, 59)
    pending_cutoff = end - timedelta(days=PENDING_WINDOW_DAYS)

    rows = []
    for customer_id, merchant_id in zip(picked_customers, picked_merchants):
        start = signup_by_customer[customer_id]  # signup day, 00:00:00
        span_seconds = int((end - start).total_seconds())
        created_at = start + timedelta(seconds=rng.randint(0, span_seconds))

        # Lognormal: many small purchases, a few big ones. Work in integer cents
        # so the amount is exactly two decimals before it reaches NUMERIC.
        median = CATEGORY_MEDIAN[category_by_merchant[merchant_id]]
        cents = int(rng.lognormvariate(math.log(median), 0.8) * 100)
        cents = min(max(cents, 100), 99_999_999)  # 1.00 to 999,999.99

        if created_at >= pending_cutoff:
            status = rng.choices(STATUSES_RECENT, weights=STATUS_WEIGHTS_RECENT, k=1)[0]
        else:
            status = rng.choices(STATUSES_SETTLED, weights=STATUS_WEIGHTS_SETTLED, k=1)[0]

        rows.append(
            {
                "customer_id": customer_id,
                "merchant_id": merchant_id,
                "amount": cents / 100,
                "currency": "PHP",  # fine for now, revisit with real FX data
                "status": status,
                "created_at": created_at,
            }
        )

    df = pd.DataFrame(rows).sort_values("created_at", kind="stable").reset_index(drop=True)
    df.insert(0, "id", range(1, len(df) + 1))  # ids follow time order
    return df


def save_csv(df: pd.DataFrame, name: str) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"Wrote {len(df)} rows to {path}")
    return path


def apply_schema(conn: Connection) -> None:
    """Run the CREATE statements. Safe to repeat (IF NOT EXISTS)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    for statement in sql.split(";"):
        # Drop comment-only lines, run whatever is left.
        body = "\n".join(
            line for line in statement.splitlines() if not line.strip().startswith("--")
        ).strip()
        if body:
            conn.exec_driver_sql(body)


def reset_tables(conn: Connection) -> None:
    conn.execute(text(f"TRUNCATE {', '.join(TRUNCATE_ORDER)}"))


def load_table(
    conn: Connection, csv_path: Path, table: str, date_cols: list[str] | None = None
) -> None:
    df = pd.read_csv(csv_path, parse_dates=date_cols or [])
    df.to_sql(table, conn, if_exists="append", index=False, chunksize=5000)
    print(f"Loaded {len(df)} rows into {table}")


def main() -> None:
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise SystemExit("DATABASE_URL not set. Check your .env file.")

    customers_df = generate_customers()
    merchants_df = generate_merchants()
    transactions_df = generate_transactions(customers_df, merchants_df)

    customers_csv = save_csv(customers_df, "customers")
    merchants_csv = save_csv(merchants_df, "merchants")
    transactions_csv = save_csv(transactions_df, "transactions")

    engine = create_engine(db_url)
    with engine.begin() as conn:  # one transaction: all or nothing
        apply_schema(conn)
        reset_tables(conn)
        # Parents first, so the foreign keys have something to point at.
        load_table(conn, customers_csv, "customers", ["signup_date"])
        load_table(conn, merchants_csv, "merchants")
        load_table(conn, transactions_csv, "transactions", ["created_at"])


if __name__ == "__main__":
    main()