import configparser
import os


CONFIG_PATH = "config/cameras.ini"


def load_camera_config():
    """Load cameras.ini. Returns a ConfigParser (empty if file is missing)."""
    config = configparser.ConfigParser()
    if os.path.exists(CONFIG_PATH):
        config.read(CONFIG_PATH)
    return config
