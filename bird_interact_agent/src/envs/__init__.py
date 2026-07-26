try:
    from src.envs.ic_env import (
        BaseEnv,
        AGENT_OBS, EVAL_OBS, CORRUPT_GOLD, ACTION_EXEC, REWARD
    )
    from src.envs.user_simulator.us_env import UserSimulatorEnv
    from src.envs.user_simulator.us_env_chat import UserSimulatorChatEnv
    from src.envs.bird_interact_env.sql_env import BirdInteractSqlEnv
    from src.envs.user_simulator.us_env_bird_interact import UserSimulatorBirdInteractEnv
except ImportError:
    BaseEnv = None
    AGENT_OBS = EVAL_OBS = CORRUPT_GOLD = ACTION_EXEC = REWARD = None
    UserSimulatorEnv = None
    UserSimulatorChatEnv = None
    BirdInteractSqlEnv = None
    UserSimulatorBirdInteractEnv = None
