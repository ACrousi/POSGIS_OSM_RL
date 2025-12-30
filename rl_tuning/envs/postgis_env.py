import gymnasium as gym
from gymnasium import spaces
import numpy as np
import os
import glob
import glob
from utils.db_connector import DBConnector
from utils.config_loader import get_param_ranges, get_defaults

class PostGISEnv(gym.Env):
    metadata = {"render_modes": ["human"]}

    def __init__(self, db_config=None, sql_dir="../../SQL", log_dir=None, disable_logging=False):
        super(PostGISEnv, self).__init__()
        
        # Connect to DB
        self.db = DBConnector(db_config=db_config)
        self.sql_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), sql_dir))
        
        # Load SQL queries
        self.queries = self._load_queries()
        
        # Define tunable parameters and their ranges (min, max)
        # We normalize actions to [-1, 1] for the agent
        self.param_ranges = get_param_ranges()
        
        # Fallback if config is missing (Safety)
        if not self.param_ranges:
            self.param_ranges = {
                "work_mem": (4, 256),                 # MB
                "cpu_tuple_cost": (0.01, 0.5),       # Float
                "random_page_cost": (1.0, 4.0),       # Float
                "max_parallel_workers_per_gather": (0, 8), # Int
                # "min_parallel_table_scan_size": (8, 1024), # Int
                "effective_cache_size": (128, 4096), # MB
                "jit_above_cost": (100000, 1000000), # Int
                "shared_buffers": (128, 4096),       # MB
                # "jit": (0, 1), # Int
            }
        self.param_keys = list(self.param_ranges.keys())
        
        # Action space: Continuous [-1, 1] for each parameter
        self.action_space = spaces.Box(
            low=-1.0, high=1.0, shape=(len(self.param_keys),), dtype=np.float32
        )
        
        # Observation space: Current normalized parameter values + last execution time (simplified)
        # Shape: len(params) + 1
        self.observation_space = spaces.Box(
            low=-np.inf, high=np.inf, shape=(len(self.param_keys) + 1,), dtype=np.float32
        )
        
        self.current_params = self._get_defaults()
        self.last_execution_time = 0.0
        
        self.disable_logging = disable_logging
        self.step_count = 0
        
        # Initialize log file with header
        # Use ALL queries found in the SQL directory
        self.target_queries = sorted(list(self.queries.keys()))
        
        # Measure baseline first
        self.baseline_query_times = self._measure_baseline()

        if not self.disable_logging:
            # Logging setup
            import datetime
            timestamp_str = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            
            if log_dir is None:
                 log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
                 
            self.log_file = os.path.join(log_dir, f"tuning_log_{timestamp_str}.csv")
            os.makedirs(os.path.dirname(self.log_file), exist_ok=True)
            
            with open(self.log_file, "w", encoding="utf-8") as f:
                # Basic columns
                header = ["step", "timestamp", "reward", "total_time_sec"]
                # Parameter columns
                header.extend(self.param_keys)
                # Query time columns
                for q in self.target_queries:
                    header.append(f"time_{q}")
                f.write(",".join(header) + "\n")
        else:
            self.log_file = None

    def _load_queries(self):
        query_files = glob.glob(os.path.join(self.sql_dir, "*.sql"))
        queries = {}
        for f in query_files:
            with open(f, 'r', encoding='utf-8') as file:
                queries[os.path.basename(f)] = file.read()
        return queries

    def _measure_baseline(self):
        print("Measuring baseline performance (default config)...")
        # Ensure defaults
        self.db.reset_config()
        self.db.restart_db()
        
        times = {}
        for q_name in self.target_queries:
            if q_name in self.queries:
                print(f"  Baseline: Running {q_name}...")
                times[q_name] = self.db.evaluate_query(self.queries[q_name])
            else:
                times[q_name] = 0.0
        
        print(f"Baseline measurement complete. Total time: {sum(times.values()):.2f}s")
        return times

    def _get_defaults(self):
        # Default starting points (mid-range or estimated defaults)
        defaults = get_defaults()
        if not defaults:
            return {
                "work_mem": 4,
                "random_page_cost": 4.0,
                "effective_cache_size": 4096,
                "cpu_tuple_cost": 0.01,
                "max_parallel_workers_per_gather": 2,
                "min_parallel_table_scan_size": 8,
                "jit": "on", # Boolean, usually 'on' or 'off' in postgres config
                "jit_above_cost": 100000,
                "shared_buffers": 128
            }
        return defaults

    def _denormalize_action(self, action):
        """Convert [-1, 1] action to actual parameter values."""
        params = {}
        for i, key in enumerate(self.param_keys):
            min_val, max_val = self.param_ranges[key]
            # Map [-1, 1] -> [min, max]
            val = min_val + (action[i] + 1.0) * 0.5 * (max_val - min_val)
            
            # Formatting
            if "cost" in key:
                params[key] = round(val, 2)
            elif key == "jit":
                # > 0.5 means on, else off. Since range is (0,1), mid is 0.5
                params[key] = "on" if val > 0.5 else "off"
            elif key == "max_parallel_workers_per_gather":
                params[key] = int(val)
            elif key == "shared_buffers":
                params[key] = f"{int(val)}MB"
            else:
                params[key] = f"{int(val)}MB" # Most sizes need units or integer
        return params

    def _normalize_obs(self, params):
        """Convert actual values to [-1, 1] range for observation."""
        obs = []
        for key in self.param_keys:
            val_str = str(params.get(key, self.param_ranges[key][0]))
            
            raw_val = params[key]
            
            # Helper to parse values
            if key == "jit":
                 val = 1.0 if raw_val == "on" else 0.0
            elif isinstance(raw_val, str) and raw_val.endswith("MB"):
                val = float(raw_val[:-2])
            else:
                val = float(raw_val)
                
            min_val, max_val = self.param_ranges[key]
            # Avoid division by zero if min == max
            denom = max_val - min_val
            if denom == 0:
                norm_val = 0.0
            else:
                norm_val = 2.0 * (val - min_val) / denom - 1.0
            obs.append(norm_val)
        return obs

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.db.reset_config()
        self.current_params = self._get_defaults() # Assume reset goes to defaults
        self.last_execution_time = 0.0
        
        obs = np.array(self._normalize_obs(self.current_params) + [0.0], dtype=np.float32)
        return obs, {}

    def step(self, action):
        # 1. Apply Action
        config_updates = self._denormalize_action(action)
        self.db.update_config(config_updates)
        self.current_params.update(config_updates) # Update local tracking
        
        # 1.1 Restart DB to clear cache (Ensure cold start for fair comparison)
        self.db.restart_db()
        
        # 2. Run Benchmark
        total_time = 0.0
        # Use a subset of queries for speed if needed, or all.
        # target_queries is defined in __init__
        
        query_times = {}
        
        for q_name in self.target_queries:
            if q_name in self.queries:
                time_taken = self.db.evaluate_query(self.queries[q_name])
                total_time += time_taken
                query_times[q_name] = time_taken
            else:
                query_times[q_name] = 0.0
        
        self.last_execution_time = total_time
        
        # 3. Calculate Reward
        # Minimize time -> Reward = -Time
        # We can also add penalties for extreme changes or instability if we could measure it.
        # reward = -total_time
        
        # New Reward: Average Percentage Improvement over Baseline
        improvements = []
        for q in self.target_queries:
            base = self.baseline_query_times.get(q, 0.0)
            curr = query_times.get(q, 0.0)
            if base > 1e-6:
                # improvement > 0 if curr < base
                imp = (base - curr) / base
            else:
                imp = 0.0
            improvements.append(imp)
            
        reward = np.mean(improvements) * 10
        
        # 4. Observation using new params
        obs = np.array(self._normalize_obs(self.current_params) + [self.last_execution_time], dtype=np.float32)
        
        terminated = False
        truncated = False
        info = {"execution_time": total_time, "config": config_updates, "query_times": query_times}
        
        # 5. Log to CSV
        if self.log_file is not None:
            try:
                import datetime
                timestamp = datetime.datetime.now().strftime("%Y-%m-d %H:%M:%S")
                self.step_count += 1
                
                # Row order: step, timestamp, reward, total_time, params..., query_times...
                row = [
                    str(self.step_count),
                    timestamp,
                    f"{reward:.4f}",
                    f"{total_time:.4f}"
                ]
                
                # Add parameters
                for key in self.param_keys:
                    # Use updated value or current value
                    val = config_updates.get(key, self.current_params.get(key))
                    row.append(str(val))
                    
                # Add query times
                for q in self.target_queries:
                    row.append(f"{query_times.get(q, 0.0):.4f}")
                
                with open(self.log_file, "a", encoding="utf-8") as f:
                    f.write(",".join(row) + "\n")
                
                # Generate/Update plot
                from analyze_results import plot_training_progress
                plot_training_progress(self.log_file)
                    
            except Exception as e:
                print(f"Logging failed: {e}")
            
        return obs, reward, terminated, truncated, info

    def close(self):
        self.db.close()
