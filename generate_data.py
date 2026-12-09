"""Generate synthetic fintech data, save CSVs to data/, load into Postgres."""
import os
import random
from datetime import date, timedelta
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

COUNTRIES = ["PH", "US", "SG", "AU", "CA", "GB"]
WEIGHTS = [85, 4, 4, 3, 2, 2]

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
SCHEMA_PATH = ROOT / "sql" / "01_schema.sql"

# Children first, parents last. TRUNCATE needs every FK-linked table in one statement.
# Add "transactions" and "merchants" ahead of "customers" as you build them.
TRUNCATE_ORDER = ["customers"]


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


def save_csv(df: pd.DataFrame, name: str) -> Path:
    DATA_DIR.mkdir(exist_ok=True)
    path = DATA_DIR / f"{name}.csv"
    df.to_csv(path, index=False)
    print(f"Wrote {len(df)} rows to {path}")
    return path


def apply_schema(conn: Connection) -> None:
    """Run the CREATE TABLE statements. Safe to repeat (IF NOT EXISTS)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    for statement in sql.split(";"):
        # Drop comment-only chunks, run the rest.
        body = "\n".join(
            line for line in statement.splitlines() if not line.strip().startswith("--")
        ).strip()
        if body:
            conn.exec_driver_sql(body)


def reset_tables(conn: Connection) -> None:
    conn.execute(text(f"TRUNCATE {', '.join(TRUNCATE_ORDER)}"))


def load_table(conn: Connection, csv_path: Path, table: str, date_cols: list[str]) -> None:
    df = pd.read_csv(csv_path, parse_dates=date_cols)
    df.to_sql(table, conn, if_exists="append", index=False)
    print(f"Loaded {len(df)} rows into {table}")


def main() -> None:
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise SystemExit("DATABASE_URL not set. Check your .env file.")

    customers_csv = save_csv(generate_customers(), "customers")

    engine = create_engine(db_url)
    with engine.begin() as conn:  # one transaction: all or nothing
        apply_schema(conn)
        reset_tables(conn)
        load_table(conn, customers_csv, "customers", ["signup_date"])


if __name__ == "__main__":
    main()