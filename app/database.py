from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase,sessionmaker
from app.config import settings
class Base(DeclarativeBase): pass
engine=create_engine(settings.db_url,pool_pre_ping=True,pool_size=3,max_overflow=2,pool_recycle=300,connect_args={"check_same_thread":False} if settings.db_url.startswith("sqlite") else {})
SessionLocal=sessionmaker(bind=engine,autoflush=False,expire_on_commit=False)
def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()
