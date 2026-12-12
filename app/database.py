"""SQLAlchemy repository for local SQLite and Neon Postgres."""
import json
import uuid
from pathlib import Path

from sqlalchemy import Column, MetaData, String, Table, Text, JSON, create_engine, select, delete, update, text, inspect
from sqlalchemy.engine import URL, make_url
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert


class Database:
    def __init__(self, directory: Path, database_url: str = ''):
        self.backend = 'postgres' if database_url.strip() else 'sqlite'
        if self.backend == 'postgres':
            try:
                url = make_url(database_url.strip())
                if url.drivername not in ('postgres', 'postgresql', 'postgresql+psycopg'):
                    raise ValueError()
                url = url.set(drivername='postgresql+psycopg')
                if not url.host or not url.database:
                    raise ValueError()
                if url.host.endswith('.neon.tech'):
                    if url.query.get('sslmode', 'require') not in ('require', 'verify-ca', 'verify-full'):
                        raise ValueError()
                    url = url.update_query_dict({'sslmode': url.query.get('sslmode', 'require')})
            except Exception:
                raise ValueError('DATABASE_URL must be a valid Postgres connection URL; Neon requires TLS.') from None
            self.engine = create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2,
                                        hide_parameters=True, connect_args={'connect_timeout': 10, 'prepare_threshold': None})
        else:
            directory.mkdir(parents=True, exist_ok=True)
            self.engine = create_engine(URL.create('sqlite', database=str(directory / 'signalcut.db')),
                                        hide_parameters=True, connect_args={'check_same_thread': False})
        self.metadata = MetaData()
        self.recordings = Table('signalcut_recordings', self.metadata,
                               Column('id', String(32), primary_key=True),
                               Column('owner_id', String(255), nullable=False, index=True),
                               Column('payload', JSON, nullable=False))
        self.settings = Table('signalcut_settings', self.metadata,
                             Column('owner_id', String(255), primary_key=True),
                             Column('key', String(80), primary_key=True), Column('value', Text, nullable=False))
        self.migrations = Table('signalcut_migrations', self.metadata, Column('version', String(80), primary_key=True))
        from sqlalchemy import Integer
        self.ai_usage = Table('signalcut_ai_usage', self.metadata,
                              Column('owner_id', String(255), primary_key=True),
                              Column('day', String(10), primary_key=True), Column('count', Integer, nullable=False))
        self.insert = pg_insert if self.backend == 'postgres' else sqlite_insert

    def initialize(self, migration_url=''):
        if self.backend == 'postgres' and migration_url:
            migration_db = Database(Path('.'), migration_url)
            try:
                self.metadata.create_all(migration_db.engine)
            finally:
                migration_db.close()
        else:
            self.metadata.create_all(self.engine)
        if self.backend == 'sqlite':
            self._adopt_legacy_sqlite()

    def _adopt_legacy_sqlite(self):
        """Copy the original app's rows once, retaining the original tables."""
        with self.engine.begin() as con:
            if con.execute(select(self.migrations).where(self.migrations.c.version == 'legacy-v1')).first():
                return
            names = inspect(con).get_table_names()
            if 'recordings' in names:
                for row in con.execute(text('SELECT id, payload FROM recordings')).mappings():
                    con.execute(self.insert(self.recordings).values(id=row['id'], owner_id='local', payload=json.loads(row['payload'])).on_conflict_do_nothing())
            if 'settings' in names:
                for row in con.execute(text('SELECT key, value FROM settings')).mappings():
                    con.execute(self.insert(self.settings).values(owner_id='local', key=row['key'], value=row['value']).on_conflict_do_nothing())
            con.execute(self.migrations.insert().values(version='legacy-v1'))

    def list_recordings(self, owner='local'):
        with self.engine.connect() as con:
            rows = con.execute(select(self.recordings).where(self.recordings.c.owner_id == owner).order_by(self.recordings.c.id)).mappings()
            return [{**r['payload'], 'id': r['id']} for r in rows]

    def save(self, record, owner='local'):
        identity = uuid.uuid4().hex
        with self.engine.begin() as con:
            con.execute(self.recordings.insert().values(id=identity, owner_id=owner, payload=record))
        return identity

    def delete(self, identity, owner='local'):
        with self.engine.begin() as con:
            return con.execute(delete(self.recordings).where(self.recordings.c.id == identity, self.recordings.c.owner_id == owner)).rowcount > 0

    def update(self, identity, record, owner='local'):
        record = {k: v for k, v in record.items() if k != 'id'}
        with self.engine.begin() as con:
            return con.execute(update(self.recordings).where(self.recordings.c.id == identity, self.recordings.c.owner_id == owner).values(payload=record)).rowcount > 0

    def goal(self, owner='local'):
        with self.engine.connect() as con:
            value = con.execute(select(self.settings.c.value).where(self.settings.c.owner_id == owner, self.settings.c.key == 'goal')).scalar_one_or_none()
        return value or 'Improve SaaS onboarding, activation and free trials'

    def set_goal(self, goal, owner='local'):
        query = self.insert(self.settings).values(owner_id=owner, key='goal', value=goal)
        with self.engine.begin() as con:
            con.execute(query.on_conflict_do_update(index_elements=['owner_id', 'key'], set_={'value': goal}))

    def ping(self):
        with self.engine.connect() as con:
            return con.execute(text('SELECT 1')).scalar_one() == 1

    def close(self):
        self.engine.dispose()
