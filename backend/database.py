"""Everything that reads or writes MongoDB."""
from pymongo import MongoClient

from config import MONGODB_DB, MONGODB_URI
from seed_data import CUSTOMERS, PRODUCTS

if not MONGODB_URI:
    raise RuntimeError("MONGODB_URI is missing in backend/.env")

client = MongoClient(MONGODB_URI, serverSelectionTimeoutMS=10000)
db = client[MONGODB_DB]
HIDE_ID = {"_id": 0}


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