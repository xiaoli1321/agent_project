from collections.abc import Generator

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from app.models import tables  # noqa: F401

    Base.metadata.create_all(bind=engine)
    migrate_user_table()


def migrate_user_table() -> None:
    inspector = inspect(engine)
    if "users" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("users")}
    with engine.begin() as connection:
        if "email" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN email VARCHAR(50)"))
            if "username" in columns:
                connection.execute(text("UPDATE users SET email = username WHERE email IS NULL"))
        if "distributor_name" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN distributor_name VARCHAR(100)"))
            if "dealer_name" in columns:
                connection.execute(text("UPDATE users SET distributor_name = dealer_name WHERE distributor_name IS NULL"))
            if "organization_name" in columns:
                connection.execute(text("UPDATE users SET distributor_name = organization_name WHERE distributor_name IS NULL"))
        if "role" not in columns:
            connection.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(50) DEFAULT 'manager'"))
            connection.execute(text("UPDATE users SET role = 'manager' WHERE role IS NULL"))
        connection.execute(text("UPDATE users SET distributor_name = 'Default Distributor' WHERE distributor_name IS NULL"))
        connection.execute(text("UPDATE users SET role = 'manager' WHERE role IS NULL"))
        connection.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email ON users (email)"))
