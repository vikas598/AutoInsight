# test_db.py
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
import os

load_dotenv()
engine = create_engine(os.getenv("DATABASE_URL_READ"))

with engine.connect() as conn:
    result = conn.execute(text("SELECT make, COUNT(*) as cnt FROM vehicles GROUP BY make ORDER BY cnt DESC"))
    for row in result:
        print(f"  {row[0]:20s} {row[1]} vehicles")
    print("\nDatabase connection OK!")