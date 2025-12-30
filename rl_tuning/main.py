
import sys
import os
import argparse
import traceback

# Add the project root to path to ensure modules are found
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.training_script import train_agent, evaluate_agent
from utils.config_loader import CONFIG

def main():
    parser = argparse.ArgumentParser(description="PostGIS RL Parameter Tuning")
    parser.add_argument("--mode", choices=["train", "tune"], default="train", help="Mode: train or tune (evaluate)")
    parser.add_argument("--model", type=str, default=None, help="Path to trained model file (required for tune mode)")
    parser.add_argument("--steps", type=int, default=None, help="Total timesteps for training (overrides .env)")
    parser.add_argument("--dbname", type=str, default="taiwan_osm", help="Target database for tuning (default: taiwan_osm)")
    
    args = parser.parse_args()

    print("=== PostGIS RL Parameter Tuning ===")
    print("Ensure your Docker container 'osm_db' is running and accessible.")
    
    # Load settings from .env
    log_dir = CONFIG.get("LOG_DIR", "logs")
    model_dir = CONFIG.get("MODEL_DIR", "models")
    
    if args.mode == "train":
        steps = args.steps if args.steps else int(CONFIG.get("TOTAL_TIMESTEPS", 100))
        print(f"Training for {steps} steps. Logs in {log_dir}, Models in {model_dir}")
        try:
            train_agent(total_timesteps=steps, model_dir=model_dir, log_dir=log_dir)
        except Exception as e:
            print(f"An error occurred during training: {e}")
            import traceback
            traceback.print_exc()
            
    elif args.mode == "tune":
        if not args.model:
            # Try to find a default model if not specified
            default_model = os.path.join(model_dir, "sac_postgis_final.zip")
            if os.path.exists(default_model):
                print(f"No model specified, using default: {default_model}")
                args.model = default_model
            else:
                print("Error: --model argument is required for tune mode, and no default model found.")
                return

        print(f"Evaluating model: {args.model}")
        print(f"Target Database: {args.dbname}")
        try:
            evaluate_agent(model_path=args.model, log_dir=log_dir, target_db=args.dbname)
        except Exception as e:
            print(f"An error occurred during evaluation: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    main()
