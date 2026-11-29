
from functools import lru_cache

from pymongo import MongoClient
from config.settings import MONGODB_URI, DATABASE_NAME


@lru_cache(maxsize=1)
def get_client():
    if not MONGODB_URI:
        raise ValueError(
            "MONGODB_URI missing. Check your .env file."
        )

    return MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=10000
    )


def get_database():
    client = get_client()

    # Verify MongoDB connectivity
    client.admin.command("ping")

    return client[DATABASE_NAME]


if __name__ == "__main__":
    try:
        db = get_database()

        print("MongoDB connected successfully!")
        print("Database:", db.name)
        print("Cluster connection: Successful")

    except Exception as error:
        print("MongoDB connection failed!")
        print(type(error).__name__, error)
