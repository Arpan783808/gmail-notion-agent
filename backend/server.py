# FILE: backend/server.py

import os
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from pymongo import MongoClient
from cryptography.fernet import Fernet
from datetime import datetime  # <-- IMPORT THE DATETIME LIBRARY

# --- INITIALIZATION ---
load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "http://localhost:3000"}})

# --- CONFIGURATION & CLIENTS ---
ENCRYPTION_KEY = os.getenv("ENCRYPTION_KEY")
MONGO_URI = os.getenv("MONGO_URI")

if not ENCRYPTION_KEY or not MONGO_URI:
    raise ValueError("ENCRYPTION_KEY and MONGO_URI must be set in the .env file")

fernet = Fernet(ENCRYPTION_KEY.encode())

client = MongoClient(MONGO_URI)
db = client.get_database("ai_email_agent")
users_collection = db.get_collection("users")


# --- API ENDPOINT ---
@app.route("/api/store_token", methods=["POST"])
def store_token():
    """
    Receives user email and refresh token, encrypts the token,
    and upserts it into the MongoDB database.
    """
    data = request.get_json()
    if not data or "email" not in data or "refreshToken" not in data:
        return (
            jsonify({"status": "error", "message": "Missing email or refreshToken"}),
            400,
        )

    email = data["email"]
    refresh_token = data["refreshToken"]

    try:
        encrypted_token = fernet.encrypt(refresh_token.encode("utf-8"))

        users_collection.update_one(
            {"email": email},
            {
                "$set": {
                    "encrypted_refresh_token": encrypted_token,
                    "is_active": True,
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )

        print(f"Successfully stored token for user: {email}")
        return (
            jsonify({"status": "success", "message": "Token stored successfully"}),
            200,
        )

    except Exception as e:
        print(f"Error storing token for {email}: {e}")
        return jsonify({"status": "error", "message": "Failed to store token"}), 500


if __name__ == "__main__":
    app.run(port=5000, debug=True)
