"""The monitoring database (Postgres in Docker Compose): two tables.

predictions  one row per scored customer, from the API or the batch job
drift_daily  one row per feature per day: the PSI against the training data
"""

from sqlalchemy import create_engine, text

from config import DATABASE_URL, ROOT

SCHEMA = (ROOT / "docker" / "init.sql").read_text()  # one definition, shared with Postgres


def engine():
    return create_engine(DATABASE_URL, pool_pre_ping=True)


def init() -> None:
    with engine().begin() as con:
        for stmt in SCHEMA.split(";"):
            body = "\n".join(ln.split("--")[0] for ln in stmt.splitlines()).strip()
            if body:
                con.execute(text(body))


if __name__ == "__main__":
    init()
    print("tables ready: predictions, drift_daily")
