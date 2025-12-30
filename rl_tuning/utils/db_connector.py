import psycopg
import time
import logging
from utils.config_loader import get_db_config, CONFIG

class DBConnector:
    def __init__(self, db_config=None):
        if db_config is None:
            db_config = get_db_config()
            
        self.host = db_config.get("host", "localhost")
        self.port = db_config.get("port", 5432)
        self.dbname = db_config.get("dbname", "taiwan_osm")
        self.user = db_config.get("user", "")
        self.password = db_config.get("password", "")
        self.container_name = CONFIG.get("DOCKER_CONTAINER_NAME", "osm_db")
        
        self.conn = None
        self.logger = logging.getLogger(__name__)

    def connect(self):
        """Establishes connection to the database."""
        try:
            self.conn = psycopg.connect(
                host=self.host,
                port=self.port,
                dbname=self.dbname,
                user=self.user,
                password=self.password,
                autocommit=True
            )
            self.logger.info("Connected to PostGIS database.")
        except Exception as e:
            self.logger.error(f"Failed to connect to database: {e}")
            raise e

    def close(self):
        """Closes the connection."""
        if self.conn:
            self.conn.close()
            self.logger.info("Connection closed.")

    def get_connection(self):
        """Returns the connection object, reconnecting if necessary."""
        if self.conn is None or self.conn.closed:
            self.connect()
        return self.conn

    def update_config(self, params: dict):
        """
        Updates PostgreSQL configuration parameters.
        params: dict of {parameter_name: value}
        """
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                for param, value in params.items():
                    # Check if value is string or int/float
                    if isinstance(value, str):
                        query = f"ALTER SYSTEM SET {param} = '{value}';"
                    else:
                        query = f"ALTER SYSTEM SET {param} = {value};"
                    cur.execute(query)
                
                # Reload configuration
                cur.execute("SELECT pg_reload_conf();")
            self.logger.info(f"Configuration updated: {params}")
            # Sleep briefly to allow reload to take effect
            time.sleep(1) 
        except Exception as e:
            self.logger.error(f"Failed to update config: {e}")
            raise e

    def drop_caches(self):
        """
        Attempts to drop OS caches in WSL2 to ensure cold start.
        Requires 'wsl' to be accessible from the host (Windows).
        This command needs to run against the docker-desktop distro where the engine lives.
        """
        import subprocess
        import platform
        
        if platform.system() != "Windows":
            return

        try:
            self.logger.info("Attempting to drop WSL caches (docker-desktop)...")
            # Using wsl -d docker-desktop is crucial because that's where the memory is held
            subprocess.run(
                ["wsl", "-d", "docker-desktop", "-e", "sh", "-c", "echo 3 > /proc/sys/vm/drop_caches"],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE
            )
            self.logger.info("WSL caches dropped successfully.")
        except Exception as e:
            # Don't crash the whole process if this fails, just log it.
            # It might fail if wsl is not installed or distro name is different.
            self.logger.warning(f"Failed to drop WSL caches: {e}")

    def restart_db(self, container_name=None):
        """Restarts the Docker container to clear caches and apply static changes."""
        import subprocess
        if container_name is None:
            container_name = self.container_name
        try:
            self.close()
            self.logger.info(f"Restarting container {container_name}...")
            
            # Drop caches BEFORE restart to clear existing pages
            self.drop_caches()
            
            subprocess.run(["docker", "restart", container_name], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Drop caches AFTER restart to ensure startup IO is also cleared (optional but thorough)
            self.drop_caches()
            
            # Wait for DB to be ready
            retries = 30
            for i in range(retries):
                try:
                    time.sleep(2) # Wait a bit before trying
                    # Temporarily suppress error logging for connection attempts
                    try:
                        self.conn = psycopg.connect(
                            host=self.host,
                            port=self.port,
                            dbname=self.dbname,
                            user=self.user,
                            password=self.password,
                            autocommit=True
                        )
                        self.logger.info("Database is back up and connected.")
                        return
                    except Exception:
                        # Expected error during restart, just wait
                        pass
                        
                    self.logger.info(f"Waiting for DB to start... ({i+1}/{retries})")
                except Exception:
                     pass
            raise Exception("Database failed to restart in time.")
            
        except Exception as e:
            self.logger.error(f"Failed to restart DB: {e}")
            raise e

    def reset_config(self):
        """Resets all configuration to defaults."""
        conn = self.get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("ALTER SYSTEM RESET ALL;")
                cur.execute("SELECT pg_reload_conf();")
            self.logger.info("Configuration reset to defaults.")
            time.sleep(1)
        except Exception as e:
            self.logger.error(f"Failed to reset config: {e}")
            raise e

    def evaluate_query(self, sql_query: str) -> float:
        """
        Executes a SQL query and returns the execution time in seconds.
        Includes rollback on error to keep connection alive.
        """
        conn = self.get_connection()
        start_time = time.time()
        try:
            with conn.cursor() as cur:
                # We can use EXPLAIN ANALYZE for more precise DB-side timing, 
                # but wall-clock time is also a valid metric for the user experience.
                # Let's use wall clock for simplicity first, or parse EXPLAIN ANALYZE if needed.
                # Given 'minimize execution time', wall clock is direct.
                cur.execute(sql_query)
            end_time = time.time()
            return end_time - start_time
        except Exception as e:
            self.logger.error(f"Query execution failed: {e}")
            # If a query fails (e.g., OOM), we might want to return a large penalty
            return 300.0 # 5 minutes penalty
