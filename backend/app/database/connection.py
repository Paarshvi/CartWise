
import os
import certifi
from pymongo import MongoClient
from pymongo.errors import ConnectionFailure
from dotenv import load_dotenv

load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")
MONGODB_DATABASE = os.getenv("MONGODB_DATABASE", "cartwise")

if not MONGODB_URI:
    raise ValueError("MONGODB_URI is missing from .env")

client = MongoClient(
    MONGODB_URI,
    tls=True,
    tlsCAFile=certifi.where(),
    authSource="admin",
    serverSelectionTimeoutMS=10000
)

db = client[MONGODB_DATABASE]


def test_connection():
    try:
        client.admin.command("ping")
        print("MongoDB Atlas connection successful!")
        return True

    except ConnectionFailure as error:
        print(f"MongoDB connection failed: {error}")
        return False
