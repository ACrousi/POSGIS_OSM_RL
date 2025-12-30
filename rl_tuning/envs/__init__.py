from gymnasium.envs.registration import register

register(
    id='PostGISEnv-v0',
    entry_point='rl_tuning.envs.postgis_env:PostGISEnv',
)
