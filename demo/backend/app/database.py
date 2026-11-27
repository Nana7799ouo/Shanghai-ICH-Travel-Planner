from pathlib import Path
import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
DEMO_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = DEMO_ROOT / 'data/database/ent205.sqlite3'
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
engine = create_engine(os.getenv('ENT205_DATABASE_URL', 'sqlite:///' + str(DB_PATH)), connect_args={'check_same_thread': False})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
class Base(DeclarativeBase):
    pass
def get_db():
    with SessionLocal() as db:
        yield db
