"""API routes only. Run: uvicorn main:app --app-dir backend --reload --port 8000"""
import csv
import io
import uuid
from datetime import datetime, timezone

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

import ai_extractor as ai
import database as db
from catalog_validator import validate_order
from config import GEMINI_API_KEY
from seed_data import REFERENCE_DATE

FILE_TYPES = {"image/jpeg", "image/png", "image/webp", "application/pdf"}
MAX_BYTES = 10 * 1024 * 1024

db.seed()
app = FastAPI(title="OrdeX")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(ai.AIError)
def ai_failed(request, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


class SignupBody(BaseModel):
    name: str
    email: str
    password: str


class SigninBody(BaseModel):
    email: str
    password: str


class ProductCreate(BaseModel):
    sku: str
    item_name: str
    category: str
    material: str = "Mild Steel"
    grade: str = ""
    finish: str = "Zinc Plated"
    size: str = ""
    length_mm: int | None = None
    standard: str = ""
    valid_units: list[str] = ["nos"]
    pieces_per_box_or_pkt: int = 100
    common_nicknames: list[str] = []


class CustomerCreate(BaseModel):
    company: str
    contact_person: str = ""
    city: str = ""
    preferred_language: str = "English"
    customer_id: str | None = None


class Followup(BaseModel):
    text: str


class Item(BaseModel):
    line_id: str | None = None
    sku: str | None = None
    raw_product_name: str
    quantity: float | None = None
    unit: str = ""
    notes: str = ""


class OrderEdit(BaseModel):
    customer_name: str | None = None
    delivery_date: str | None = None
    delivery_notes: str = ""
    detected_language: str = "English"
    items: list[Item]


def now():
    return datetime.now(timezone.utc).isoformat()


def find(order_id):
    order = db.get_order(order_id)
    if not order:
        raise HTTPException(404, "Order not found")
    return order


def current_user(
    authorization: str = Header(default=""),
    token: str = Query(default=""),
):
    raw = authorization[7:].strip() if authorization.startswith("Bearer ") else token.strip()
    session = db.get_session(raw)
    if not session:
        raise HTTPException(401, "Please sign in to continue.")
    return session


def recheck(order, draft, actor=None, message=None, action="ORDER_EDITED"):
    """Validate a draft, auto-add new customer if unverified & unambiguous, merge into order and save."""
    catalog = db.products()
    result = validate_order(draft, catalog, db.customers())
    raw_name = (draft.get("customer_name") or "").strip()
    if raw_name and result["customer_status"] == "UNVERIFIED" and not result["customer_candidates"]:
        added = db.add_customer({
            "company": raw_name,
            "preferred_language": result["detected_language"],
        })
        if added:
            db.log_activity(actor, "CUSTOMER_AUTO_ADDED", "Customer", added["customer_id"], f"Auto-added '{added['company']}' from order")
        result = validate_order(draft, catalog, db.customers())
    order.update(result)
    order.update(updated_at=now(), confirmed_at=None)
    if message:
        order["messages"].append({"role": "customer", "text": message, "timestamp": now()})
        question = order["clarification_question"]
        if question:
            order["messages"].append({"role": "assistant", "text": question, "timestamp": now()})
    saved = db.save_order(order)
    db.log_activity(
        actor,
        action,
        "Order",
        saved["order_id"],
        f"Customer: {saved.get('customer_name') or 'Not set'} | Items: {len(saved.get('items', []))} | Status: {saved['status']}",
    )
    return saved


@app.get("/api/health")
def health():
    return {
        "status": "ok", "database": "mongodb", "gemini_configured": bool(GEMINI_API_KEY),
        "reference_date": REFERENCE_DATE,
        "catalog_count": len(db.products()), "customer_count": len(db.customers()),
    }


@app.post("/api/auth/signup", status_code=201)
def signup(body: SignupBody):
    if not body.name.strip() or not body.email.strip() or len(body.password) < 4:
        raise HTTPException(400, "Provide name, email, and a password (min 4 characters).")
    user = db.create_user(body.name, body.email, body.password)
    if not user:
        raise HTTPException(409, "An account with this email already exists.")
    token = db.create_session(user)
    db.log_activity(user, "USER_SIGNUP", "User", user["user_id"], f"Created account ({user['email']})")
    return {"token": token, "user": user}


@app.post("/api/auth/signin")
def signin(body: SigninBody):
    user = db.authenticate_user(body.email, body.password)
    if not user:
        raise HTTPException(401, "Invalid email or password.")
    token = db.create_session(user)
    db.log_activity(user, "USER_SIGNIN", "User", user["user_id"], f"Signed in ({user['email']})")
    return {"token": token, "user": user}


@app.post("/api/auth/signout")
def signout(authorization: str = Header(default=""), user=Depends(current_user)):
    raw = authorization[7:].strip() if authorization.startswith("Bearer ") else ""
    db.log_activity(user, "USER_SIGNOUT", "User", user["user_id"], f"Signed out ({user['email']})")
    db.delete_session(raw)
    return {"ok": True}


@app.get("/api/auth/me")
def me(user=Depends(current_user)):
    return {"user_id": user["user_id"], "name": user["name"], "email": user["email"]}


@app.get("/api/activity")
def activity(search: str = "", user=Depends(current_user)):
    q = search.strip().lower()
    logs = db.activity_logs()
    if not q:
        return logs
    return [
        l for l in logs
        if q in " ".join([l.get("actor_name", ""), l.get("action", ""), l.get("target_id", ""), l.get("details", "")]).lower()
    ]


@app.get("/api/catalog")
def catalog(search: str = "", user=Depends(current_user)):
    q = search.strip().lower()
    return [
        p for p in db.products()
        if q in " ".join([p["sku"], p["item_name"], p["category"], *p["common_nicknames"]]).lower()
    ]


@app.post("/api/catalog", status_code=201)
def create_catalog_product(body: ProductCreate, user=Depends(current_user)):
    product = body.model_dump()
    product["sku"] = product["sku"].strip().upper()
    product["item_name"] = product["item_name"].strip()
    product["valid_units"] = [u.strip().lower() for u in product["valid_units"] if u.strip()] or ["nos"]
    product["common_nicknames"] = [n.strip() for n in product["common_nicknames"] if n.strip()]
    saved = db.add_product(product)
    if not saved:
        raise HTTPException(409, f"SKU '{product['sku']}' already exists")
    db.log_activity(user, "CATALOG_PRODUCT_ADDED", "Product", saved["sku"], saved["item_name"])
    return saved


@app.get("/api/customers")
def customers(user=Depends(current_user)):
    return db.customers()


@app.post("/api/customers", status_code=201)
def create_customer(body: CustomerCreate, user=Depends(current_user)):
    saved = db.add_customer(body.model_dump())
    if not saved:
        raise HTTPException(400, "Customer company name is required")
    db.log_activity(user, "CUSTOMER_ADDED", "Customer", saved["customer_id"], saved["company"])
    return saved


@app.put("/api/customers/{customer_id}")
def update_customer_route(customer_id: str, body: CustomerCreate, user=Depends(current_user)):
    updated = db.update_customer(customer_id, body.model_dump())
    if not updated:
        raise HTTPException(404, "Customer not found")
    db.log_activity(user, "CUSTOMER_UPDATED", "Customer", updated["customer_id"], f"{updated['company']} ({updated['preferred_language']})")
    return updated


@app.get("/api/orders")
def list_orders(user=Depends(current_user)):
    orders = db.orders()
    count = lambda status: sum(o["status"] == status for o in orders)
    summary = {
        "total": len(orders),
        "needs_clarification": count("NEEDS_CLARIFICATION"),
        "ready_for_review": count("READY_FOR_REVIEW"),
        "confirmed": count("CONFIRMED"),
    }
    return {"summary": summary, "orders": orders}


@app.get("/api/orders/{order_id}")
def get_order(order_id: str, user=Depends(current_user)):
    return find(order_id)


@app.post("/api/orders/intake")
def intake(text: str = Form(""), language_hint: str = Form("Auto"), file: UploadFile | None = File(None), user=Depends(current_user)):
    data = file.file.read() if file and file.filename else None
    name = file.filename if data is not None else None
    if data is not None:
        if file.content_type not in FILE_TYPES:
            raise HTTPException(400, "Upload a JPG, PNG, WEBP or PDF file.")
        if not data or len(data) > MAX_BYTES:
            raise HTTPException(400, "The file is empty or larger than 10 MB.")
    text = text.strip()
    if not text and not data:
        raise HTTPException(400, "Type a message or upload a file.")

    draft = ai.extract(text, data, file.content_type if data else None)
    if language_hint != "Auto":
        draft["detected_language"] = language_hint
    order = {
        "order_id": f"ORD-{uuid.uuid4().hex[:6].upper()}", "created_at": now(),
        "source_type": "file" if name else "text", "source_filename": name,
        "extraction_mode": "gemini", "messages": [],
    }
    return recheck(order, draft, actor=user, message=text or f"[Uploaded {name}]", action="ORDER_CREATED")


@app.post("/api/orders/{order_id}/followup")
def followup(order_id: str, payload: Followup, user=Depends(current_user)):
    order = find(order_id)
    text = payload.text.strip()
    if not text:
        raise HTTPException(400, "Message is empty.")
    return recheck(order, ai.apply_followup(order, text), actor=user, message=text, action="ORDER_FOLLOWUP")


@app.put("/api/orders/{order_id}")
def edit_order(order_id: str, payload: OrderEdit, user=Depends(current_user)):
    return recheck(find(order_id), payload.model_dump(), actor=user, action="ORDER_EDITED")


@app.post("/api/orders/{order_id}/confirm")
def confirm(order_id: str, user=Depends(current_user)):
    order = find(order_id)
    if order["status"] == "NEEDS_CLARIFICATION":
        raise HTTPException(400, order["clarification_question"])
    order.update(status="CONFIRMED", confirmed_at=now(), updated_at=now())
    saved = db.save_order(order)
    db.log_activity(user, "ORDER_CONFIRMED", "Order", order_id, f"Confirmed for {order.get('customer_name') or 'Customer'}")
    return saved


@app.get("/api/orders/{order_id}/export")
def export(order_id: str, user=Depends(current_user)):
    order = find(order_id)
    if order["status"] != "CONFIRMED":
        raise HTTPException(400, "Confirm the order before exporting.")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["Order ID", "Customer", "Delivery Date", "Delivery Notes",
                     "SKU", "Product", "Quantity", "Unit", "Item Notes"])
    for i in order["items"]:
        writer.writerow([order_id, order["customer_name"], order["delivery_date"], order["delivery_notes"],
                         i["sku"], i["product_name"], i["quantity"], i["unit"], i["notes"]])
    db.log_activity(user, "ORDER_EXPORTED", "Order", order_id, f"Exported CSV ({len(order['items'])} items)")
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{order_id}.csv"'})


@app.delete("/api/orders/{order_id}")
def delete(order_id: str, user=Depends(current_user)):
    if not db.delete_order(order_id):
        raise HTTPException(404, "Order not found")
    db.log_activity(user, "ORDER_DELETED", "Order", order_id, "Deleted order")
    return {"deleted": True}