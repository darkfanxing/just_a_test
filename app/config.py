import yaml

with open('config.yaml', 'r') as file:
    config_data = yaml.safe_load(file)

class Config:
    def __init__(self):
        self.REDIS_HOST = config_data['redis']['host']
        self.REDIS_PORT = config_data['redis']['port']

CONFIG = Config()