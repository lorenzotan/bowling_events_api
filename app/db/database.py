from decouple import config
from sqlmodel import create_engine

postgres_url = config("DATABASE_URL")
# pool_pre_ping replaces pooled connections that died with a DB restart.
engine = create_engine(postgres_url, echo=True, pool_pre_ping=True)
