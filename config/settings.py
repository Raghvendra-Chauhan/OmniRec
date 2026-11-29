import os
from dotenv import load_dotenv

load_dotenv()

PROJECT_NAME = "OmniRec"
DATABASE_NAME = "omnirec_db"

MONGODB_URI = os.getenv("MONGODB_URI")

DOMAINS = [
    "movies",
    "books",
    "music",
    "products"
]

CONTENT_WEIGHT = 0.60
COLLABORATIVE_WEIGHT = 0.40

TOP_N_RECOMMENDATIONS = 10
