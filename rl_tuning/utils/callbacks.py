
import os
import csv
import numpy as np
import torch
from stable_baselines3.common.callbacks import BaseCallback

class DetailedLogCallback(BaseCallback):
    """
    Callback for logging PPO internals (mu, sigma) and environment metrics.
    """
    def __init__(self, log_dir, log_name="detailed_training_log.csv", verbose=0):
        super(DetailedLogCallback, self).__init__(verbose)
        self.log_path = os.path.join(log_dir, log_name)
        self.file_handler = None
        self.csv_writer = None
        self.param_keys = None # Will be populated from env
        
    def _init_callback(self) -> None:
        # Create log dir if needed
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        
        # Open file
        self.file_handler = open(self.log_path, "w", newline="", encoding="utf-8")
        self.csv_writer = csv.writer(self.file_handler)
        
        # Get parameter keys from the environment
        # Note: self.training_env is a VecEnv, so we access the first env
        base_env = self.training_env.envs[0]
        # Unwrap if wrapped (e.g. Monitor)
        while hasattr(base_env, "env"):
            if hasattr(base_env, "param_keys"):
                break
            base_env = base_env.env
            
        self.param_keys = getattr(base_env, "param_keys", [])
        
        # Build Header
        header = ["step", "reward"]
        
        # Add Mu and Sigma columns for each param
        for key in self.param_keys:
            header.append(f"mu_{key}")
            header.append(f"sigma_{key}")
            header.append(f"action_{key}") # The actual normalized action taken
            
        # Add execution time
        header.append("execution_time")
        
        # Add query times (assuming all steps have same queries, check first step info later? 
        # But we need header now. Accessing env to see query list)
        self.target_queries = getattr(base_env, "target_queries", [])
        for q in self.target_queries:
            header.append(f"time_{q}")
            
        self.csv_writer.writerow(header)
        self.file_handler.flush()

    def _on_step(self) -> bool:
        # 1. Get Policy Distribution (Mu, Sigma)
        with torch.no_grad():
            if "obs_tensor" in self.locals:
                # PPO case
                obs = self.locals["obs_tensor"]
                distribution = self.model.policy.get_distribution(obs)
                
                # Extract Mu and Sigma
                # Distribution is DiagGaussianDistribution
                if hasattr(distribution, "distribution"):
                    mu = distribution.distribution.loc.cpu().numpy()[0]
                    sigma = distribution.distribution.scale.cpu().numpy()[0]
                else:
                    mu = np.zeros(len(self.param_keys))
                    sigma = np.zeros(len(self.param_keys))

            else:
                # SAC / Off-Policy case (accessing via self.model is a bit hacky but works for callbacks)
                # self.model._last_obs is usually available for off-policy algos
                obs = self.model._last_obs
                # Convert to tensor
                obs_tensor, _ = self.model.policy.obs_to_tensor(obs)
                
                # SAC Actor has get_action_dist_params
                if hasattr(self.model.policy, "actor") and hasattr(self.model.policy.actor, "get_action_dist_params"):
                    mean_actions, log_std, _ = self.model.policy.actor.get_action_dist_params(obs_tensor)
                    mu = mean_actions.cpu().numpy()[0]
                    sigma = log_std.exp().cpu().numpy()[0]
                else:
                    # Fallback or unknown policy type
                    mu = np.zeros(len(self.param_keys))
                    sigma = np.zeros(len(self.param_keys))
        
        # 2. Get Action and Reward from the step
        # PPO: 'actions', SAC: 'action'
        if "actions" in self.locals:
            actions = self.locals["actions"][0]
        elif "action" in self.locals:
            actions = self.locals["action"][0]
        else:
             actions = np.zeros(len(self.param_keys))

        # rewards are in self.locals['rewards'] (from the step that just happened)
        # Both PPO and SAC collect_rollouts define 'rewards'
        rewards = self.locals["rewards"][0]
        
        # 3. Get Info (Execution times)
        # self.locals['infos'] is a list of info dicts
        infos = self.locals["infos"][0]
        execution_time = infos.get("execution_time", 0.0)
        query_times = infos.get("query_times", {})
        
        # 4. Prepare Row
        row = [self.num_timesteps, rewards]
        
        # Append Mu, Sigma, Action for each param
        for i, key in enumerate(self.param_keys):
            # Check bounds to avoid index errors if params mismatch
            m = mu[i] if i < len(mu) else 0.0
            s = sigma[i] if i < len(sigma) else 0.0
            a = actions[i] if i < len(actions) else 0.0
            
            row.append(f"{m:.4f}")
            row.append(f"{s:.4f}")
            row.append(f"{a:.4f}")
            
        row.append(f"{execution_time:.4f}")
        
        for q in self.target_queries:
            val = query_times.get(q, 0.0)
            row.append(f"{val:.4f}")
            
        # 5. Write
        self.csv_writer.writerow(row)
        self.file_handler.flush()
        
        return True

    def _on_training_end(self) -> None:
        if self.file_handler:
            self.file_handler.close()
            
        # Plot the detailed log
        try:
            from analyze_results import plot_detailed_log
            plot_detailed_log(self.log_path)
        except Exception as e:
            print(f"Failed to plot detailed log: {e}")
