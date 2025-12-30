import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from utils.db_connector import DBConnector

def reset_config():
    print("Resetting PostgreSQL configuration...")
    try:
        db = DBConnector()
        db.connect()
        db.reset_config()
        print("Success! Configuration reset to defaults.")
        db.close()
    except Exception as e:
        print(f"Failed to reset config: {e}")

if __name__ == "__main__":
    reset_config()
