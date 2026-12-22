"""API routes only. Run: uvicorn main:app --app-dir backend --reload --port 8000"""
import csv
import io
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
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
app = FastAPI(title="ORDEX")


@app.exception_handler(ai.AIError)
def ai_failed(request, error):
    return JSONResponse({"detail": str(error)}, status_code=503)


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


def recheck(order, draft, message=None):
    """Validate a draft, auto-add new customer if unverified & unambiguous, merge into order and save."""
    catalog = db.products()
    result = validate_order(draft, catalog, db.customers())
    raw_name = (draft.get("customer_name") or "").strip()
    if raw_name and result["customer_status"] == "UNVERIFIED" and not result["customer_candidates"]:
        db.add_customer({
            "company": raw_name,
            "preferred_language": result["detected_language"],
        })
        result = validate_order(draft, catalog, db.customers())
    order.update(result)
    order.update(updated_at=now(), confirmed_at=None)
    if message:
        order["messages"].append({"role": "customer", "text": message, "timestamp": now()})
        question = order["clarification_question"]
        if question:
            order["messages"].append({"role": "assistant", "text": question, "timestamp": now()})
    return db.save_order(order)


@app.get("/api/health")
def health():
    return {
        "status": "ok", "database": "mongodb", "gemini_configured": bool(GEMINI_API_KEY),
        "reference_date": REFERENCE_DATE,
        "catalog_count": len(db.products()), "customer_count": len(db.customers()),
    }


@app.get("/api/catalog")
def catalog(search: str = ""):
    q = search.strip().lower()
    return [
        p for p in db.products()
        if q in " ".join([p["sku"], p["item_name"], p["category"], *p["common_nicknames"]]).lower()
    ]


@app.post("/api/catalog", status_code=201)
def create_catalog_product(body: ProductCreate):
    product = body.model_dump()
    product["sku"] = product["sku"].strip().upper()
    product["item_name"] = product["item_name"].strip()
    product["valid_units"] = [u.strip().lower() for u in product["valid_units"] if u.strip()] or ["nos"]
    product["common_nicknames"] = [n.strip() for n in product["common_nicknames"] if n.strip()]
    saved = db.add_product(product)
    if not saved:
        raise HTTPException(409, f"SKU '{product['sku']}' already exists")
    return saved


@app.get("/api/customers")
def customers():
    return db.customers()


@app.post("/api/customers", status_code=201)
def create_customer(body: CustomerCreate):
    saved = db.add_customer(body.model_dump())
    if not saved:
        raise HTTPException(400, "Customer company name is required")
    return saved


@app.put("/api/customers/{customer_id}")
def update_customer_route(customer_id: str, body: CustomerCreate):
    updated = db.update_customer(customer_id, body.model_dump())
    if not updated:
        raise HTTPException(404, "Customer not found")
    return updated


@app.get("/api/orders")
def list_orders():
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
def get_order(order_id: str):
    return find(order_id)


@app.post("/api/orders/intake")
def intake(text: str = Form(""), language_hint: str = Form("Auto"), file: UploadFile | None = File(None)):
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
    return recheck(order, draft, text or f"[Uploaded {name}]")


@app.post("/api/orders/{order_id}/followup")
def followup(order_id: str, payload: Followup):
    order = find(order_id)
    text = payload.text.strip()
    if not text:
        raise HTTPException(400, "Message is empty.")
    return recheck(order, ai.apply_followup(order, text), text)


@app.put("/api/orders/{order_id}")
def edit_order(order_id: str, payload: OrderEdit):
    return recheck(find(order_id), payload.model_dump())


@app.post("/api/orders/{order_id}/confirm")
def confirm(order_id: str):
    order = find(order_id)
    if order["status"] == "NEEDS_CLARIFICATION":
        raise HTTPException(400, order["clarification_question"])
    order.update(status="CONFIRMED", confirmed_at=now(), updated_at=now())
    return db.save_order(order)


@app.get("/api/orders/{order_id}/export")
def export(order_id: str):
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
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{order_id}.csv"'})


@app.delete("/api/orders/{order_id}")
def delete(order_id: str):
    if not db.delete_order(order_id):
        raise HTTPException(404, "Order not found")
    return {"deleted": True}