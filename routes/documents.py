from fastapi import APIRouter, HTTPException
from database import documents_collection
from models.document import Document

from bson import ObjectId
from datetime import datetime
import hashlib

from fastapi import UploadFile, File

import io

from docx import Document as DocxDocument
from pypdf import PdfReader

import mammoth

router = APIRouter()

# -------------------------------------------------
# READ FUNCTION
# -------------------------------------------------

def read_txt(file_bytes):
    try:
        return file_bytes.decode("utf-8")
    except:
        return ""


def read_docx(file_bytes):
    try:
        with io.BytesIO(file_bytes) as docx_file:
            result = mammoth.convert_to_html(docx_file)
            html = result.value
            return html
    except:
        return ""


def read_pdf(file_bytes):
    try:
        reader = PdfReader(io.BytesIO(file_bytes))

        text = ""

        for page in reader.pages:
            extracted = page.extract_text()
            if extracted:
                text += extracted + "\n"

        return text
    except:
        return ""

# -------------------------------------------------
# HASH FUNCTION
# -------------------------------------------------

def hash_document(content: str):
    return hashlib.sha256(content.encode()).hexdigest()


# -------------------------------------------------
# SERIALIZE DOCUMENT
# -------------------------------------------------

def serialize(doc):
    doc["_id"] = str(doc["_id"])
    return doc


# -------------------------------------------------
# CREATE DOCUMENT
# -------------------------------------------------

@router.post("/documents")
async def create_document(document: Document):

    content_hash = hash_document(document.content)

    doc = {
        "title": document.title,
        "content": document.content,

        "author": document.author,
        "author_id": document.author_id,

        "hash": content_hash,
        "signature": None,

        "signed": False,
        "status": "unsigned",

        "history": [
            {
                "date": datetime.utcnow(),
                "action": "created"
            }
        ],

        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    result = await documents_collection.insert_one(doc)

    doc["_id"] = str(result.inserted_id)

    return doc


# -------------------------------------------------
# GET ALL DOCUMENTS
# -------------------------------------------------

@router.get("/documents")
async def get_documents():

    docs = []

    async for doc in documents_collection.find():
        docs.append(serialize(doc))

    return docs


# -------------------------------------------------
# GET ONE DOCUMENT
# -------------------------------------------------

@router.get("/documents/{doc_id}")
async def get_document(doc_id: str):

    doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    if not doc:
        return {"error": "Document not found"}

    return serialize(doc)

# -------------------------------------------------
# GET ONE DOCUMENT FOR HASH
# -------------------------------------------------

@router.get("/documents/hash/{hash}")
async def get_document_by_hash(hash: str):
    doc = await documents_collection.find_one({"hash": hash})
    if not doc:
        return {"status": "invalid"}
    doc["_id"] = str(doc["_id"])
    return doc

# -------------------------------------------------
# UPDATE DOCUMENT TITLE
# -------------------------------------------------

@router.patch("/documents/{doc_id}/title")
async def update_document_title(doc_id: str, data: dict):

    title = data.get("title")

    if not title:
        return {"error": "Title required"}

    await documents_collection.update_one(
        {"_id": ObjectId(doc_id)},
        {
            "$set": {
                "title": title,
                "updated_at": datetime.utcnow()
            },
            "$push": {
                "history": {
                    "date": datetime.utcnow(),
                    "action": "title_changed"
                }
            }
        }
    )

    doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    return serialize(doc)

# -------------------------------------------------
# UPDATE DOCUMENT
# -------------------------------------------------

@router.put("/documents/{doc_id}")
async def update_document(doc_id: str, document: Document):

    existing_doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    if not existing_doc:
        return {"error": "Document not found"}

    new_hash = hash_document(document.content)

    signature = existing_doc.get("signature")

    # --------------------------------
    # DETERMINE STATUS
    # --------------------------------

    if not signature:

        status = "unsigned"
        signed = False
        action = "edited"

    elif signature == new_hash:

        status = "signed"
        signed = True
        action = "edited"

    else:

        status = "changed"
        signed = False
        action = "edited_after_sign"


    await documents_collection.update_one(
        {"_id": ObjectId(doc_id)},
        {
            "$set": {
                "title": document.title,
                "content": document.content,

                "author": document.author,
                "author_id": document.author_id,

                "hash": new_hash,

                "signed": signed,
                "status": status,

                "updated_at": datetime.utcnow()
            },

            "$push": {
                "history": {
                    "date": datetime.utcnow(),
                    "action": action
                }
            }
        }
    )

    doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    return serialize(doc)


# -------------------------------------------------
# SIGN DOCUMENT
# -------------------------------------------------

@router.post("/documents/{doc_id}/sign")
async def sign_document(doc_id: str):

    doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    if not doc:
        return {"error": "Document not found"}

    content_hash = hash_document(doc["content"])

    await documents_collection.update_one(
        {"_id": ObjectId(doc_id)},
        {
            "$set": {
                "signature": content_hash,
                "hash": content_hash,

                "signed": True,
                "status": "signed",

                "updated_at": datetime.utcnow()
            },

            "$push": {
                "history": {
                    "date": datetime.utcnow(),
                    "action": "signed"
                }
            }
        }
    )

    doc = await documents_collection.find_one(
        {"_id": ObjectId(doc_id)}
    )

    return serialize(doc)

# -------------------------------------------------
# UPLOAD DOCUMENT
# -------------------------------------------------

@router.post("/documents/upload")
async def upload_document(file: UploadFile = File(...), author: str = "", author_id: str = ""):

    filename = file.filename.lower()
    file_bytes = await file.read()
    text = ""

    if filename.endswith(".txt"):
        text = read_txt(file_bytes)

    elif filename.endswith(".docx"):
        text = read_docx(file_bytes)

    elif filename.endswith(".pdf"):
        text = read_pdf(file_bytes)

    else:
        return {"error": "Unsupported file format"}

    if not text.strip():
        return {"error": "File contains no readable text"}

    content_hash = hash_document(text)

    doc = {
        "title": file.filename,
        "content": text,

        "author": author,
        "author_id": author_id,

        "hash": content_hash,
        "signature": None,

        "signed": False,
        "status": "unsigned",

        "history": [
            {
                "date": datetime.utcnow(),
                "action": "uploaded"
            }
        ],

        "created_at": datetime.utcnow(),
        "updated_at": datetime.utcnow()
    }

    result = await documents_collection.insert_one(doc)

    doc["_id"] = str(result.inserted_id)

    return doc

# -------------------------------------------------
# GET USER DOCUMENTS
# -------------------------------------------------

@router.get("/documents/user/{user_id}")
async def get_user_documents(user_id: str):
    docs = []
    async for doc in documents_collection.find({
        "author_id": user_id
    }):
        docs.append(serialize(doc))
    return docs

    # -------------------------------------------------
# DELETE DOCUMENT
# -------------------------------------------------

@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    try:
        result = await documents_collection.delete_one(
            {"_id": ObjectId(doc_id)}
        )

        if result.deleted_count == 0:
            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        return {
            "message": "Document deleted successfully",
            "deleted_id": doc_id
        }

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=f"Error deleting document: {str(e)}"
        )