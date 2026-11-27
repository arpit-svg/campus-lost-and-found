# config.py
# All settings are read from environment variables.
# On your laptop they come from the .env file, on AWS Elastic Beanstalk
# you set them in: Configuration -> Updates, monitoring and logging -> Environment properties

import os
from dotenv import load_dotenv

load_dotenv()  # loads values from .env file (if it exists)

SECRET_KEY = os.environ.get("SECRET_KEY", "change-this-secret-key")

# AWS settings
AWS_REGION = os.environ.get("AWS_REGION", "us-east-1")
S3_BUCKET = os.environ.get("S3_BUCKET", "campus-lost-found-images")

# DynamoDB table names
USERS_TABLE = os.environ.get("USERS_TABLE", "LF_Users")
ITEMS_TABLE = os.environ.get("ITEMS_TABLE", "LF_Items")
MESSAGES_TABLE = os.environ.get("MESSAGES_TABLE", "LF_Messages")

# Anyone who registers with this email becomes the admin
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@thapar.edu").lower()

# Image upload settings
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
MAX_IMAGE_SIZE_MB = 5

CATEGORIES = [
    "Electronics",
    "ID Card",
    "Books & Notes",
    "Wallet / Purse",
    "Keys",
    "Bags",
    "Clothing",
    "Water Bottle",
    "Jewellery / Accessories",
    "Others",
]
