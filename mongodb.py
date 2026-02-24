import os

import certifi
from dotenv import load_dotenv
from pymongo.mongo_client import MongoClient


def main() -> None:
    """Simple connectivity check.

    Set `MONGO_DB_URL` (or `MONGODB_KEY`) via environment variables or a local `.env`.
    Do NOT hardcode credentials in source code.
    """

    load_dotenv()
    mongo_url = os.getenv("MONGO_DB_URL") or os.getenv("MONGODB_KEY")
    if not mongo_url:
        raise SystemExit("Missing MONGO_DB_URL (or MONGODB_KEY).")

    ca = certifi.where()
    client = MongoClient(mongo_url, tlsCAFile=ca)
    client.admin.command("ping")
    print("MongoDB ping ok")


if __name__ == "__main__":
    main()