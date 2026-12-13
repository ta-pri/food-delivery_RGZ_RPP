import os

from sqlalchemy import URL, create_engine

url = URL.create(
    "postgresql+psycopg",
    username="delivery",
    password=os.environ["POSTGRES_PASSWORD"],
    host=os.getenv("DB_HOST", "db"),
    database="delivery",
)
engine = create_engine(url, pool_pre_ping=True)
