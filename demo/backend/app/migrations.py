"""Small explicit SQLite migrations, with a consistent backup before alteration."""
import sqlite3
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from sqlalchemy import inspect,text
from .database import DEMO_ROOT

def migrate_plan_created_at(engine,backup_root=None):
    inspector=inspect(engine)
    if 'plans' not in inspector.get_table_names() or 'created_at' in {column['name'] for column in inspector.get_columns('plans')}:return None
    if engine.dialect.name!='sqlite':raise RuntimeError('Plan timestamp migration supports the local SQLite database only')
    database=engine.url.database
    backup=None
    if database and database!=':memory:':
        root=Path(backup_root) if backup_root else DEMO_ROOT/'outputs/database-migrations'
        root.mkdir(parents=True,exist_ok=True)
        (root/'.gitignore').write_text('*\n!.gitignore\n',encoding='utf-8')
        backup=root/('plans-created-at-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')+'.sqlite3')
        with closing(sqlite3.connect(database)) as source,closing(sqlite3.connect(str(backup))) as target:source.backup(target)
    with engine.begin() as conn:
        # No backfill: historical generation times are unknown, so they remain NULL.
        if 'created_at' not in {row[1] for row in conn.exec_driver_sql('PRAGMA table_info(plans)')}:
            conn.execute(text('ALTER TABLE plans ADD COLUMN created_at VARCHAR(40) NULL'))
    return backup
