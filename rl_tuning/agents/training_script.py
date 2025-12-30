import os
import time
from stable_baselines3 import PPO, SAC
from stable_baselines3.common.callbacks import CheckpointCallback


from envs.postgis_env import PostGISEnv
from utils.callbacks import DetailedLogCallback
from utils.config_loader import CONFIG

def train_agent(total_timesteps=1000, model_dir="models", log_dir="logs"):
    """
    Trains a PPO or SAC agent on the PostGISEnv based on RL_ALGORITHM env var.
    """
    # Create valid log dirs
    os.makedirs(model_dir, exist_ok=True)
    os.makedirs(log_dir, exist_ok=True)
    
    # Load algorithm choice
    rl_algorithm = CONFIG.get("RL_ALGORITHM", "SAC").upper()
    print(f"Algorithm selected: {rl_algorithm}")

    # TensorBoard logs
    tensorboard_log = os.path.join(log_dir, f"{rl_algorithm.lower()}_tensorboard")
    os.makedirs(tensorboard_log, exist_ok=True)

    # Create a unique run folder for this training session
    import datetime
    run_id = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = os.path.join(log_dir, f"{rl_algorithm}_{run_id}")
    os.makedirs(run_dir, exist_ok=True)
    print(f"Saving logs for this run to: {run_dir}")
    print(f"TensorBoard logging to: {tensorboard_log}")

    # Initialize Env
    from stable_baselines3.common.monitor import Monitor
    from gymnasium.wrappers import TimeLimit
    
    # Wrap env: 
    # 1. TimeLimit to ensure episodes finish and rewards are logged (e.g. every 20 steps)
    # 2. Monitor to capture episode metrics for TB
    env = PostGISEnv(log_dir=run_dir)
    max_steps = int(CONFIG.get("MAX_EPISODE_STEPS", 20))
    env = TimeLimit(env, max_episode_steps=max_steps)
    env = Monitor(env, filename=os.path.join(run_dir, "monitor.csv"))
    
    # Initialize Agent
    if rl_algorithm == "PPO":
        model = PPO("MlpPolicy", env, verbose=1, 
                    tensorboard_log=tensorboard_log,
                    n_steps=64, 
                    batch_size=32,
                    learning_rate=0.0001,
                    n_epochs=4,
                    ent_coef=0.0,
                    policy_kwargs=dict(log_std_init=0))
    elif rl_algorithm == "SAC":
        model = SAC(
            "MlpPolicy", 
            env, 
            verbose=1,
            gradient_steps=20,
            learning_starts=32,  # 先隨便跑 32 步存點資料就開始訓練
            buffer_size=10000,    # 記住最近 10000 步的經驗
            batch_size=32,
            ent_coef='auto',       # 自動調整探索程度，很方便
            tensorboard_log=tensorboard_log,
            policy_kwargs=dict(net_arch=dict(pi=[64, 64], qf=[64, 64]))
        )
    else:
        raise ValueError(f"Unknown RL_ALGORITHM: {rl_algorithm}. Must be 'PPO' or 'SAC'.")

    # Train
    print(f"Starting training for {total_timesteps} timesteps with {rl_algorithm}...")
    checkpoint_callback = CheckpointCallback(save_freq=100, save_path=model_dir, name_prefix=f"{rl_algorithm.lower()}_postgis")
    logger_callback = DetailedLogCallback(log_dir=run_dir)
    
    model.learn(total_timesteps=total_timesteps, callback=[checkpoint_callback, logger_callback], tb_log_name=f"{rl_algorithm}_{run_id}")
    
    # Save final model
    model.save(f"{model_dir}/{rl_algorithm.lower()}_postgis_final")
    print("Training finished.")
    
    env.close()


def evaluate_agent(model_path, log_dir="logs", target_db=None):
    """
    Loads a trained model and evaluates it against the baseline.
    """
    # Create log dir if not exists
    os.makedirs(log_dir, exist_ok=True)
    
    # Determine Algorithm
    filename = os.path.basename(model_path).lower()
    if "ppo" in filename:
        algo_class = PPO
        algo_name = "PPO"
    elif "sac" in filename:
        algo_class = SAC
        algo_name = "SAC"
    else:
        print(f"Could not infer algorithm from filename '{filename}'. Defaulting to SAC.")
        algo_class = SAC
        algo_name = "SAC"
        
    print(f"Loading {algo_name} model from {model_path}...")
    try:
        model = algo_class.load(model_path)
    except Exception as e:
        print(f"Failed to load model: {e}")
        return

    # Initialize Env (This measures baseline automatically)
    print("Initializing Environment...")
    
    db_config = None
    if target_db:
         db_config = {"dbname": target_db}
         
    env = PostGISEnv(log_dir=log_dir, db_config=db_config, disable_logging=True)
    
    print("Resetting Environment...")
    obs,info = env.reset()
    
    print("Predicting best parameters...")
    # Predict deterministic action
    action, _states = model.predict(obs, deterministic=True)
    
    print("Applying tuned parameters and measuring performance...")
    # Step environment
    obs, reward, terminated, truncated, info = env.step(action)
    
    # Extract results
    tuned_times = info.get("query_times", {})
    baseline_times = env.baseline_query_times
    
    config = info.get("config", {})
    
    # Print Report
    print("\n" + "="*60)
    print(f"{'EVALUATION REPORT':^60}")
    print("="*60)
    
    print(f"\n{'Tuned Configuration':^60}")
    print("-" * 60)
    for k, v in config.items():
        print(f"{k:<35} : {v}")
    
    print("\n" + "="*80)
    print(f"{'Query Performance Comparison':^80}")
    print("="*80)
    print(f"{'Query Name':<30} | {'Baseline (s)':<15} | {'Tuned (s)':<15} | {'Improvement':<15}")
    print("-" * 80)
    
    total_base = 0.0
    total_tuned = 0.0
    
    for q in sorted(list(set(list(baseline_times.keys()) + list(tuned_times.keys())))):
        base = baseline_times.get(q, 0.0)
        tuned = tuned_times.get(q, 0.0)
        
        total_base += base
        total_tuned += tuned
        
        if base > 1e-6:
            imp = (base - tuned) / base * 100
            imp_str = f"{imp:+.2f}%"
        else:
            imp_str = "N/A"
            
        print(f"{q:<30} | {base:<15.4f} | {tuned:<15.4f} | {imp_str:<15}")
        
    print("-" * 80)
    if total_base > 1e-6:
        total_imp = (total_base - total_tuned) / total_base * 100
        total_imp_str = f"{total_imp:+.2f}%"
    else:
        total_imp_str = "N/A"
        
    print(f"{'TOTAL':<30} | {total_base:<15.4f} | {total_tuned:<15.4f} | {total_imp_str:<15}")
    print("="*80 + "\n")
    
    # Cleanup
    env.close()

if __name__ == "__main__":
    train_agent()
