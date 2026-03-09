from motor.motor_asyncio import AsyncIOMotorClient

MONGO_URL = "mongodb://admin:admin@localhost:27017"
client = AsyncIOMotorClient(MONGO_URL)
db = client["cryptonote"]
documents_collection = db["documents"]
users_collection = db["users"]