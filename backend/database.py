"""Everything that reads or writes MongoDB."""
import hashlib
import hmac
import secrets
from datetime import datetime, timezone

from pymongo import MongoClient

from config import MONGODB_DB, MONGODB_URI
from seed_data import CUSTOMERS, PRODUCTS

if not MONGODB_URI:
    raise RuntimeError("MONGODB_URI is missing in backend/.env")

client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=10000)
db = client[MONGODB_DB]
HIDE_ID = {"_id": 0}


def _now():
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"{salt}${digest}"


def _verify_password(password: str, stored: str) -> bool:
    if "$" not in stored:
        return False
    salt, _ = stored.split("$", 1)
    return hmac.compare_digest(_hash_password(password, salt), stored)


def create_user(name: str, email: str, password: str):
    clean_email = email.strip().lower()
    if db.users.find_one({"email": clean_email}):
        return None
    user = {
        "user_id": f"U-{secrets.token_hex(4).upper()}",
        "name": name.strip(),
        "email": clean_email,
        "password_hash": _hash_password(password),
        "created_at": _now(),
    }
    db.users.insert_one(dict(user))
    return {"user_id": user["user_id"], "name": user["name"], "email": user["email"]}


def authenticate_user(email: str, password: str):
    user = db.users.find_one({"email": email.strip().lower()}, HIDE_ID)
    if not user or not _verify_password(password, user.get("password_hash", "")):
        return None
    return {"user_id": user["user_id"], "name": user["name"], "email": user["email"]}


def create_session(user: dict) -> str:
    token = secrets.token_urlsafe(32)
    db.sessions.insert_one({
        "token": token,
        "user_id": user["user_id"],
        "name": user["name"],
        "email": user["email"],
        "created_at": _now(),
    })
    return token


def get_session(token: str):
    if not token:
        return None
    return db.sessions.find_one({"token": token}, HIDE_ID)


def delete_session(token: str):
    if token:
        db.sessions.delete_one({"token": token})


def log_activity(actor: dict | None, action: str, target_type: str, target_id: str, details: str = ""):
    actor = actor or {"name": "System", "email": ""}
    doc = {
        "log_id": f"LOG-{secrets.token_hex(4).upper()}",
        "timestamp": _now(),
        "actor_name": actor.get("name", "System"),
        "actor_email": actor.get("email", ""),
        "action": action,
        "target_type": target_type,
        "target_id": target_id,
        "details": details,
    }
    db.activity_logs.insert_one(dict(doc))
    return doc


def activity_logs(limit: int = 150):
    return list(db.activity_logs.find({}, HIDE_ID).sort("timestamp", -1).limit(limit))


def seed():
    """Load master data the first time only. Fails loudly if Atlas is unreachable."""
    client.admin.command("ping")
    if not db.products.count_documents({}):
        db.products.insert_many([dict(p) for p in PRODUCTS])
    if not db.customers.count_documents({}):
        db.customers.insert_many([dict(c) for c in CUSTOMERS])


def products():
    return list(db.products.find({}, HIDE_ID))


def customers():
    return list(db.customers.find({}, HIDE_ID))


def orders():
    return list(db.orders.find({}, HIDE_ID).sort("updated_at", -1))


def get_order(order_id):
    return db.orders.find_one({"order_id": order_id}, HIDE_ID)


def save_order(order):
    db.orders.replace_one({"order_id": order["order_id"]}, dict(order), upsert=True)
    return order


def delete_order(order_id):
    return db.orders.delete_one({"order_id": order_id}).deleted_count > 0


def add_product(product):
    if db.products.find_one({"sku": product["sku"]}):
        return None
    db.products.insert_one(dict(product))
    return product


def add_customer(customer):
    company = (customer.get("company") or "").strip()
    if not company:
        return None
    existing = db.customers.find_one(
        {"company": {"$regex": f"^{company}$", "$options": "i"}},
        HIDE_ID,
    )
    if existing:
        return existing
    if not customer.get("customer_id"):
        nums = [
            int(c["customer_id"][1:])
            for c in db.customers.find({}, {"customer_id": 1, "_id": 0})
            if c.get("customer_id", "").startswith("C") and c["customer_id"][1:].isdigit()
        ]
        next_num = max(nums, default=0) + 1
        customer["customer_id"] = f"C{next_num:03d}"
    doc = {
        "customer_id": customer["customer_id"],
        "company": company,
        "contact_person": (customer.get("contact_person") or "").strip(),
        "city": (customer.get("city") or "").strip(),
        "preferred_language": (customer.get("preferred_language") or "English").strip(),
    }
    db.customers.insert_one(dict(doc))
    return doc


def update_customer(customer_id, updates):
    existing = db.customers.find_one({"customer_id": customer_id}, HIDE_ID)
    if not existing:
        return None
    doc = {
        "customer_id": customer_id,
        "company": (updates.get("company") or existing["company"]).strip(),
        "contact_person": (updates.get("contact_person") if updates.get("contact_person") is not None else existing.get("contact_person", "")).strip(),
        "city": (updates.get("city") if updates.get("city") is not None else existing.get("city", "")).strip(),
        "preferred_language": (updates.get("preferred_language") or existing.get("preferred_language", "English")).strip(),
    }
    db.customers.replace_one({"customer_id": customer_id}, dict(doc))
    return doc