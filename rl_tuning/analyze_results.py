import pandas as pd
import glob
import os
import matplotlib.pyplot as plt

def plot_training_progress(log_file, output_image_path=None):
    try:
        if not os.path.exists(log_file):
            return
            
        df = pd.read_csv(log_file)
        if df.empty:
            return

        if output_image_path is None:
             output_image_path = log_file.replace('.csv', '.png')

        # Create a figure with 3 subplots
        fig, (ax0, ax1, ax2) = plt.subplots(3, 1, figsize=(10, 12), sharex=True)

        # Plot Reward
        ax0.plot(df['step'], df['reward'], label='Reward (Avg % Improvement)', color='green', linewidth=2)
        ax0.set_ylabel('Reward')
        ax0.set_title('Training Progress - Reward')
        ax0.grid(True)
        ax0.legend()

        # Plot Total Time
        ax1.plot(df['step'], df['total_time_sec'], label='Total Time', color='black', linewidth=2)
        ax1.set_ylabel('Total Execution Time (s)')
        ax1.set_title('Training Progress - Execution Time')
        ax1.grid(True)
        ax1.legend()

        # Plot Individual Query Times
        query_cols = [c for c in df.columns if c.startswith('time_')]
        if query_cols:
            for q in query_cols:
                ax2.plot(df['step'], df[q], label=q.replace('time_', ''), linestyle='--')
        
            ax2.set_xlabel('Step')
            ax2.set_ylabel('Query Time (s)')
            ax2.set_title('Individual SQL Query Performance')
            ax2.grid(True)
            # Place legend outside to avoid clutter if many queries
            ax2.legend(bbox_to_anchor=(1.05, 1), loc='upper left', borderaxespad=0.)
        
        plt.tight_layout()
        plt.savefig(output_image_path)
        plt.close(fig) 

    except Exception as e:
        print(f"Error generating plot: {e}")


def plot_detailed_log(log_file, output_image_path=None):
    """
    Plots Mu and Sigma from the detailed training log.
    """
    try:
        if not os.path.exists(log_file):
            return
        
        df = pd.read_csv(log_file)
        if df.empty:
            return

        if output_image_path is None:
            output_image_path = log_file.replace('.csv', '.png')
            
        # Find all param names (mu_*)
        mu_cols = [c for c in df.columns if c.startswith('mu_')]
        params = [c.replace('mu_', '') for c in mu_cols]
        
        if not params:
            return
            
        # Layout: One subplot per parameter? Or gathered?
        # If many params, maybe just plot a few or use subplots.
        # Let's do a grid of subplots, 2 columns.
        import math
        n_params = len(params)
        cols = 2
        rows = math.ceil(n_params / cols)
        
        fig, axes = plt.subplots(rows, cols, figsize=(15, 3 * rows), sharex=True)
        axes = axes.flatten()
        
        for i, param in enumerate(params):
            ax = axes[i]
            if f'mu_{param}' in df.columns and f'sigma_{param}' in df.columns:
                # Plot Mu
                ax.plot(df['step'], df[f'mu_{param}'], label=f'Mu', color='blue')
                # Plot Confidence Interval (Mu +/- Sigma) - illustrating exploration
                sigma = df[f'sigma_{param}']
                ax.fill_between(df['step'], df[f'mu_{param}'] - sigma, df[f'mu_{param}'] + sigma, color='blue', alpha=0.2, label='Sigma Range')
                
                # Plot Action taken if available
                if f'action_{param}' in df.columns:
                    ax.scatter(df['step'], df[f'action_{param}'], alpha=0.3, s=2, color='red', label='Action')
                
                ax.set_title(param)
                ax.grid(True)
                if i == 0:
                    ax.legend(loc='upper right')
        
        # Hide empty subplots
        for j in range(i+1, len(axes)):
            axes[j].axis('off')
            
        plt.tight_layout()
        plt.savefig(output_image_path)
        plt.close(fig)
        
    except Exception as e:
        print(f"Error generating detailed plot: {e}")

def analyze_best_params(log_dir="logs"):
    # Find all csv files starting with tuning_log, recursively
    files = glob.glob(os.path.join(log_dir, "**", "tuning_log_*.csv"), recursive=True)
    if not files:
        print("No log files found in", log_dir)
        return

    # Pick the latest file
    latest_file = max(files, key=os.path.getctime)
    print(f"Analyzing latest log file: {latest_file}")
    
    # Generate plot for the latest file
    plot_training_progress(latest_file)
    print(f"Generated plot for {latest_file}")
    
    try:
        df = pd.read_csv(latest_file)
        
        # Sort by total_time_sec (Ascending) -> Fast is better
        # or reward (Descending) -> High is better
        # Since reward = -total_time, they are equivalent.
        
        best_run = df.loc[df['total_time_sec'].idxmin()]
        
        print("\n=== Best Configuration Found ===")
        print(f"Step: {best_run['step']}")
        print(f"Timestamp: {best_run['timestamp']}")
        print(f"Total Execution Time: {best_run['total_time_sec']} seconds")
        print("-------------------------------")
        print("Parameters:")
        
        # Filter out metadata columns to show just params
        metadata_cols = ['step', 'timestamp', 'reward', 'total_time_sec']
        # Also filter query time columns (starting with time_)
        param_cols = [c for c in df.columns if c not in metadata_cols and not c.startswith('time_')]
        
        for p in param_cols:
            print(f"  {p}: {best_run[p]}")
            
        print("-------------------------------")
        print("Query Breakdown:")
        query_cols = [c for c in df.columns if c.startswith('time_')]
        for q in query_cols:
            print(f"  {q}: {best_run[q]} s")
            
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error reading log file: {e}")

if __name__ == "__main__":
    analyze_best_params()
