import os

def load_config(env_path=".env"):
    """
    Simple .env loader to avoid external dependencies if desired, 
    or we can strictly use python-dotenv.
    Here we implement a simple parser for standard KEY=VALUE format.
    """
    config = {}
    if not os.path.exists(env_path):
        print(f"Warning: {env_path} not found. Using empty config.")
        return config
        
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            
            if "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    return config

# Load config once
# Assumes the .env is in the same directory as the package root or specified path
# Adjust path as necessary relative to where this script is imported
_ENV_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
CONFIG = load_config(_ENV_PATH)

def get_db_config():
    return {
        "host": CONFIG.get("DB_HOST", "localhost"),
        "port": CONFIG.get("DB_PORT", "5432"),
        "dbname": CONFIG.get("DB_NAME", "taiwan_osm"),
        "user": CONFIG.get("DB_USER", ""),
        "password": CONFIG.get("DB_PASSWORD", "")
    }

def get_param_ranges():
    """Parses range strings 'MIN,MAX' into tuples (min, max)."""
    ranges = {}
    # Mapping our internal keys to env keys
    key_map = {
        "work_mem": "PARAM_WORK_MEM",
        "random_page_cost": "PARAM_RANDOM_PAGE_COST",
        "cpu_tuple_cost": "PARAM_CPU_TUPLE_COST",
        "effective_cache_size": "PARAM_EFFECTIVE_CACHE_SIZE",
        "max_parallel_workers_per_gather": "PARAM_MAX_PARALLEL_WORKERS_PER_GATHER",
        "min_parallel_table_scan_size": "PARAM_MIN_PARALLEL_TABLE_SCAN_SIZE",
        "jit": "PARAM_JIT",
        "jit_above_cost": "PARAM_JIT_ABOVE_COST",
        "shared_buffers": "PARAM_SHARED_BUFFERS"
    }
    
    for param_key, env_key in key_map.items():
        val_str = CONFIG.get(env_key)
        if val_str:
            try:
                min_v, max_v = val_str.split(",")
                # Auto detect type
                if "." in min_v or "." in max_v:
                     ranges[param_key] = (float(min_v), float(max_v))
                else:
                     ranges[param_key] = (int(min_v), int(max_v))
            except ValueError:
                print(f"Error parsing range for {env_key}: {val_str}")
    
    return ranges

def get_defaults():
    """Parses default values."""
    defaults = {}
    key_map = {
        "work_mem": "DEFAULT_WORK_MEM",
        "random_page_cost": "DEFAULT_RANDOM_PAGE_COST",
        "cpu_tuple_cost": "DEFAULT_CPU_TUPLE_COST",
        "effective_cache_size": "DEFAULT_EFFECTIVE_CACHE_SIZE",
        "max_parallel_workers_per_gather": "DEFAULT_MAX_PARALLEL_WORKERS_PER_GATHER",
        "min_parallel_table_scan_size": "DEFAULT_MIN_PARALLEL_TABLE_SCAN_SIZE",
        "jit": "DEFAULT_JIT",
        "jit_above_cost": "DEFAULT_JIT_ABOVE_COST",
        "shared_buffers": "DEFAULT_SHARED_BUFFERS"
    }
    
    for param_key, env_key in key_map.items():
        val = CONFIG.get(env_key)
        if val:
            # Handle JIT specially if it's 'on'/'off'
            if param_key == "jit":
                defaults[param_key] = val # Keep as string 'on'
            elif "." in val:
                defaults[param_key] = float(val)
            else:
                try:
                    defaults[param_key] = int(val)
                except:
                    defaults[param_key] = val
                    
    return defaults
