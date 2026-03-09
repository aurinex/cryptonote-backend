from fastapi import APIRouter
from database import users_collection
from bson import ObjectId

router = APIRouter()


def serialize(user):
    user["_id"] = str(user["_id"])
    return user


# -------------------------------------------------
# GET USER
# -------------------------------------------------

@router.get("/users/{user_id}")
async def get_user(user_id: str):

    user = await users_collection.find_one({
        "_id": ObjectId(user_id)
    })

    if not user:
        return {"error": "User not found"}

    return serialize(user)