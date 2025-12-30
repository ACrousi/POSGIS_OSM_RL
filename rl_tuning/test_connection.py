import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils.db_connector import DBConnector

def test_connection():
    print("Testing connection to PostGIS...")
    try:
        db = DBConnector()
        db.connect()
        print("Success! Connected to database.")
        
        print("Testing query execution...")
        time_taken = db.evaluate_query("SELECT 1;")
        print(f"Query executed in {time_taken:.4f} seconds.")
        
        db.close()
    except Exception as e:
        print(f"Connection failed: {e}")
        print("Please ensure the Docker container is running and ports are mapped correctly.")

if __name__ == "__main__":
    test_connection()
