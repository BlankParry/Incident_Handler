import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base

# Using SQLite for the prototype as per "simplicity over scale" [cite: 31, 37]
SQLALCHEMY_DATABASE_URL = "sqlite:///./incident_system.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """
    Initializes the database schema based on models.py.
    Also runs migrations to add any missing columns.
    """
    # Create all tables (if they don't exist)
    Base.metadata.create_all(bind=engine)
    
    # Run migration to add any missing columns
    try:
        import sys
        import os
        # Add parent directory to path to import migrate_db
        parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        if parent_dir not in sys.path:
            sys.path.insert(0, parent_dir)
        from migrate_db import migrate_database
        migrate_database()
    except ImportError:
        # Migration script not found, skip (for production deployments)
        pass
    except Exception as e:
        # Log but don't fail - schema might already be up to date
        import logging
        logging.getLogger(__name__).warning(f"Migration check failed: {str(e)}")