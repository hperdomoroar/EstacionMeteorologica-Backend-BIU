import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

load_dotenv()


class Base(DeclarativeBase):
    pass


database_url = URL.create(
    drivername="mysql+pymysql",
    username=os.getenv("DB_USER", "estacion_app"),
    password=os.getenv("DB_PASSWORD", ""),
    host=os.getenv("DB_HOST", "127.0.0.1"),
    port=int(os.getenv("DB_PORT", "3306")),
    database=os.getenv("DB_NAME", "estacion_meteorologica"),
    query={"charset": "utf8mb4"},
)

db_ssl_ca = os.getenv("DB_SSL_CA", "").strip()
connect_args = (
    {
        "ssl_ca": db_ssl_ca,
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
    }
    if db_ssl_ca
    else {}
)

engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
