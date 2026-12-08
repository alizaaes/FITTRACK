import os
class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-development-key")
    DATABASE = os.environ.get("DATABASE_PATH", "/app/data/fittrack.db")
