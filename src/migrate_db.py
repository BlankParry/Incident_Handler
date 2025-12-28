"""
Database migration script to add new columns to existing database.
Adds acknowledged_at, resolved_at, and current_level columns to incidents table.
"""
import sqlite3
from app.database import SQLALCHEMY_DATABASE_URL

def migrate_database():
    """
    Adds missing columns to the incidents table if they don't exist.
    Safe to run multiple times - checks for column existence first.
    """
    # Extract database path from SQLAlchemy URL
    db_path = SQLALCHEMY_DATABASE_URL.replace("sqlite:///", "")
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Get existing columns
        cursor.execute("PRAGMA table_info(incidents)")
        existing_columns = [row[1] for row in cursor.fetchall()]
        
        # Add missing columns
        if 'acknowledged_at' not in existing_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN acknowledged_at DATETIME")
            print("Added column: acknowledged_at")
        
        if 'resolved_at' not in existing_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN resolved_at DATETIME")
            print("Added column: resolved_at")
        
        if 'current_level' not in existing_columns:
            cursor.execute("ALTER TABLE incidents ADD COLUMN current_level INTEGER DEFAULT 1")
            print("Added column: current_level")
        
        # Update existing incidents to have current_level = 1 if NULL
        cursor.execute("UPDATE incidents SET current_level = 1 WHERE current_level IS NULL")
        
        # Check if title index exists (for deduplication)
        cursor.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='ix_incidents_title'")
        if not cursor.fetchone():
            cursor.execute("CREATE INDEX ix_incidents_title ON incidents(title)")
            print("Added index: ix_incidents_title")
        
        conn.commit()
        conn.close()
        
        print("Migration completed successfully!")
        return True
        
    except Exception as e:
        print(f"Migration error: {str(e)}")
        return False

if __name__ == "__main__":
    migrate_database()

