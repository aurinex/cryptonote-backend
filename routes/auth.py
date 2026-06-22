from fastapi import APIRouter
from database import users_collection

from datetime import datetime
import random

router = APIRouter()

@router.post("/auth/login")
async def login(data: dict):
    email = data.get("email")
    if not email:
        return {"error": "Email is required"}
    user = await users_collection.find_one({"email": email})
    if not user:
        return {"error": "User not found"}
    code = str(random.randint(100000, 999999))
    await users_collection.update_one(
        {"email": email},
        {"$set": {"code": code}}
    )
    print("EMAIL CODE:", code)
    return {"message": "Verification code sent", "code": code}

@router.post("/auth/register")
async def register(data: dict):
    email = data.get("email")
    name = data.get("name")
    surname = data.get("surname")
    if not email or not name or not surname:
        return {"error": "Missing fields"}
    code = str(random.randint(100000, 999999))
    existing = await users_collection.find_one({"email": email})
    if existing:
        await users_collection.update_one(
            {"email": email},
            {
                "$set": {
                    "code": code,
                    "name": name,
                    "surname": surname
                }
            }
        )
    else:
        await users_collection.insert_one({
            "email": email,
            "name": name,
            "surname": surname,
            "verified": False,
            "code": code,
            "created_at": datetime.utcnow()
        })
    print("EMAIL CODE:", code)
    return {"message": "Verification code sent", "code": code}

@router.post("/auth/verify")
async def verify(data: dict):
    email = data.get("email")
    code = data.get("code")
    user = await users_collection.find_one({"email": email})
    if not user:
        return {"error": "User not found"}
    if user["code"] != code:
        return {"error": "Invalid code"}
    await users_collection.update_one(
        {"email": email},
        {"$set": {"verified": True}}
    )
    return {
        "user_id": str(user["_id"]),
        "name": user["name"],
        "surname": user["surname"],
        "email": user["email"]
    }