"""
Quick database schema inspector
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from db.postgresql import engine
from sqlalchemy import inspect, text

print("🔍 Inspecting PostgreSQL Schema...\n")

# Method 1: SQLAlchemy Inspector
insp = inspect(engine)
print("📊 All Tables:", insp.get_table_names())

# Method 2: Raw SQL
with engine.connect() as conn:
    print("\n" + "="*60)
    print("TABLE: sessions")
    print("="*60)
    
    result = conn.execute(text("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'sessions'
        ORDER BY ordinal_position
    """))
    
    for row in result:
        print(f"  {row[0]:20s} {row[1]:20s} NULL={row[2]}")
    
    print("\n" + "="*60)
    print("TABLE: queries")
    print("="*60)
    
    result = conn.execute(text("""
        SELECT column_name, data_type, is_nullable
        FROM information_schema.columns
        WHERE table_name = 'queries'
        ORDER BY ordinal_position
    """))
    
    for row in result:
        print(f"  {row[0]:20s} {row[1]:20s} NULL={row[2]}")

print("\n✅ Inspection complete!")
