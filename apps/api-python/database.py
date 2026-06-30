from __future__ import annotations

import os
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from models import Base


def database_url() -> str:
    return os.getenv("DATABASE_URL", "sqlite:///./cn2vn_dev.db")


engine = create_engine(
    database_url(),
    connect_args={"check_same_thread": False} if database_url().startswith("sqlite") else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    if database_url().startswith("sqlite"):
        reconcile_sqlite_schema()


def reconcile_sqlite_schema() -> None:
    with engine.begin() as connection:
        series_columns = connection.exec_driver_sql("PRAGMA table_info(series_insights)").all()
        series_column_names = {column[1] for column in series_columns}

        if series_columns and "generated_at" not in series_column_names:
            connection.exec_driver_sql("ALTER TABLE series_insights ADD COLUMN generated_at DATETIME")

        job_columns = connection.exec_driver_sql("PRAGMA table_info(video_jobs)").all()
        job_column_names = {column[1] for column in job_columns}
        if job_columns and "transcript_source" not in job_column_names:
            connection.exec_driver_sql("ALTER TABLE video_jobs ADD COLUMN transcript_source VARCHAR(20) DEFAULT 'hybrid'")
        if job_columns and "dubbed_volume" not in job_column_names:
            connection.exec_driver_sql("ALTER TABLE video_jobs ADD COLUMN dubbed_volume NUMERIC(4, 2) DEFAULT 1.0")
        if job_columns and "bgm_volume" not in job_column_names:
            connection.exec_driver_sql("ALTER TABLE video_jobs ADD COLUMN bgm_volume NUMERIC(4, 2) DEFAULT 0.08")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
