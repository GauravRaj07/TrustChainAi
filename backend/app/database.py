
import os
from pymongo import MongoClient
from dotenv import load_dotenv

load_dotenv()

MONGO_URI = os.getenv("MONGO_URI")

client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=5000
)

db = client["TrustChainDB"]

applications = db["applications"]
evidence = db["evidence"]
decisions = db["decisions"]
conflicts = db["conflicts"]
audit_logs = db["audit_logs"]
feedback = db["feedback"]


prediction_history = db["prediction_history"]

def check_database_connection():
    try:
        client.admin.command("ping")
        print("MongoDB Atlas Connected!")
        return True
    except Exception as e:
        print("Database Error:", e)
        return False

