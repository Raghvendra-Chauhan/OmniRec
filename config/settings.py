
import os
from dotenv import load_dotenv

load_dotenv()

PROJECT_NAME = "OmniRec"

DOMAINS = [
    "movies",
    "books",
    "music",
    "products"
]

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = "omnirec_db"

CONTENT_WEIGHT = 0.60
COLLABORATIVE_WEIGHT = 0.40

TOP_N_RECOMMENDATIONS = 10
