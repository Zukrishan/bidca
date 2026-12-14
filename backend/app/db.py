import os
from motor.motor_asyncio import AsyncIOMotorClient
from app.config import logger  # noqa: F401  (ensures .env is loaded first)

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]
