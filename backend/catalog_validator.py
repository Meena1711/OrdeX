"""The code DECIDES: customer, product, quantity and unit checks."""
import re
from difflib import get_close_matches

UNITS = {
    "nos": "no nos pc pcs piece pieces unit units number numbers",
    "box": "box boxes bx",
    "kg": "kg kgs kilo kilos kilogram kilograms",
    "pkt": "pkt pkts pack packs packet packets",
    "mtr": "m mtr mtrs meter meters metre metres",
}

# Order matters: specific names come before general ones.
CATEGORIES = {
    "Spring Washer": ["spring washer", "lock washer"],
    "Plain Washer": ["washer", "vasher"],
    "Self Drilling Screw": ["self drilling", "sds", "roofing screw", "self screw"],
    "Allen Bolt": ["allen", "ln key", "socket head", "cap screw"],
    "Anchor Bolt": ["anchor"],
    "Threaded Rod": ["threaded rod", "thread rod", "gutka", "stud"],
    "Hex Nut": ["nut"],
    "Hex Bolt": ["bolt", "shatkon"],
}

MATERIALS = {
    "Stainless Steel": r"\b(ss|ss304|304|stainless)\b",
    "Carbon Steel": r"\b(ht|8\.8|high tensile)\b",
    "Mild Steel": r"\b(ms|4\.6|mild)\b",
}


def normalize_unit(unit):
    word = (unit or "").strip().lower().rstrip(".")
    return next((name for name, aliases in UNITS.items() if word in aliases.split()), word)


def find_category(text):
    for category, words in CATEGORIES.items():
        if any(re.search(rf"\b{w}s?\b", text) for w in words):
            return category
    # Spelling mistakes such as "bollt" or "wahser"
    single = {w: c for c, words in CATEGORIES.items() for w in words if " " not in w}
    for word in re.findall(r"[a-z]{3,}", text):
        close = get_close_matches(word, single, n=1, cutoff=0.8)
        if close:
            return single[close[0]]
    return None


def find_products(name, catalog):
    """Return every catalog item that fits ALL the details the customer stated."""
    text = name.lower()
    exact = [p for p in catalog if text in (p["sku"].lower(), p["item_name"].lower())]
    if exact:
        return exact

    category = find_category(text)
    if not category or re.search(r"\b(brass|copper|nylon|alumin\w*)\b", text):
        return []
    found = [p for p in catalog if p["category"] == category]

    size = re.search(r"\bm\s?(\d+)|\b(\d+)\s?g\b", text)
    length = re.search(r"(?:x|\*)\s?(\d+)|\b(\d+)\s?mm\b", text)
    size = (f"M{size[1]}" if size[1] else f"{size[2]}G") if size else None
    length = int(length[1] or length[2]) if length else None
    if re.search(r"\b1\s?(m|mtr|meter|metre)\b", text):
        length = 1000
    if not size and length and length <= 16:  # "hex bolt 10 mm" means M10
        size, length = f"M{length}", None

    if size:
        found = [p for p in found if p["size"] == size]
    if length:
        found = [p for p in found if p["length_mm"] == length]
    if category in ("Hex Bolt", "Hex Nut", "Plain Washer"):
        for material, pattern in MATERIALS.items():
            if re.search(pattern, text):
                found = [p for p in found if p["material"] == material]
    return found


def check_item(item, catalog, line_id):
    name = (item.get("raw_product_name") or "").strip()
    quantity = item.get("quantity")
    unit = normalize_unit(item.get("unit"))
    line = {
        "line_id": line_id, "raw_product_name": name, "product_name": name, "sku": None,
        "size": item.get("size") or "", "length_mm": item.get("length_mm"), "material": item.get("material") or "",
        "quantity": quantity, "unit": unit, "raw_unit": item.get("unit") or "",
        "notes": item.get("notes") or "", "valid_units": [], "candidates": [], "missing_attrs": [],
    }

    def result(status, issue=""):
        return {**line, "status": status, "issue": issue}

    if item.get("doubt") or item.get("is_unreadable") or not name:
        return result("UNREADABLE", item.get("doubt") or "This line is unclear.")

    matches = [p for p in catalog if p["sku"] == item.get("sku")] or find_products(name, catalog)
    if not matches:
        return result("NOT_IN_CATALOG", f"'{name}' is not in the catalog.")

    keys = ("sku", "item_name", "valid_units", "pieces_per_box_or_pkt")
    line["candidates"] = [{k: p[k] for k in keys} for p in matches[:12]]
    line["valid_units"] = sorted({u for p in matches for u in p["valid_units"]})

    sizes = {p["size"] for p in matches if p.get("size")}
    lengths = {p["length_mm"] for p in matches if p.get("length_mm")}
    materials = {p["material"] for p in matches if p.get("material")}
    if len(sizes) == 1:
        line["size"] = next(iter(sizes))
    if len(lengths) == 1:
        line["length_mm"] = next(iter(lengths))
    if len(materials) == 1:
        line["material"] = next(iter(materials))

    problems = []
    if len(matches) == 1:
        line["sku"], line["product_name"] = matches[0]["sku"], matches[0]["item_name"]
    else:
        missing = []
        if len(sizes) > 1:
            missing.append("size")
        if len(lengths) > 1:
            missing.append("length")
        if len(materials) > 1:
            missing.append("material")
        line["missing_attrs"] = missing or ["size", "length", "material"]
        problems.append(("AMBIGUOUS_MATCH", f"{len(matches)} products match. Specify {', '.join(line['missing_attrs'])}."))
    if not quantity or quantity <= 0:
        problems.append(("MISSING_QUANTITY", "Quantity is missing."))
    if not unit:
        problems.append(("MISSING_UNIT", f"Unit is missing ({'/'.join(line['valid_units'])})."))
    elif unit not in line["valid_units"]:
        problems.append(("INVALID_UNIT", f"'{unit}' is not valid. Use {'/'.join(line['valid_units'])}."))

    if problems:
        return result(problems[0][0], " ".join(text for _, text in problems))
    return result("VALID")


def match_customer(name, customers):
    query = (name or "").strip().lower()
    if not query:
        return "MISSING", None, []
    for c in customers:
        if query in (c["customer_id"].lower(), c["company"].lower(), c["contact_person"].lower()):
            return "MATCHED", c, [c]
    words = set(query.split())
    close = [
        c for c in customers
        if words <= set(c["company"].lower().split()) or words <= set(c["contact_person"].lower().split())
    ]
    # Two Sharmas: ask instead of picking one.
    if len(close) == 1:
        return "MATCHED", close[0], close
    return "UNVERIFIED", None, close


ASK = {
    "English": ("Please confirm: ", "customer name", "delivery date"),
    "Hindi": ("Kripya confirm karein: ", "customer ka naam", "delivery date"),
    "Telugu": ("Dayachesi confirm cheyandi: ", "customer peru", "delivery date"),
}

ITEM_ASK = {
    "English": {"unclear": "please clarify this line", "missing": "not in our catalog, replace or remove?",
                "spec": "which {attrs}?", "qty": "what quantity?", "unit": "which unit?"},
    "Hindi": {"unclear": "yeh line clear karein", "missing": "catalog mein nahi hai, badlein ya hatayein?",
              "spec": "kaunsa {attrs}?", "qty": "kitni quantity?", "unit": "kaunsi unit?"},
    "Telugu": {"unclear": "ee line clear ga cheppandi", "missing": "maa catalog lo ledu, marchala leda teeseyala?",
               "spec": "ee {attrs}?", "qty": "entha quantity?", "unit": "ee unit?"},
}


def item_question(item, language):
    ask = ITEM_ASK[language]
    if item["status"] == "UNREADABLE":
        parts = [ask["unclear"]]
    elif item["status"] == "NOT_IN_CATALOG":
        parts = [ask["missing"]]
    else:
        parts = []
        if not item["sku"]:
            attrs = ", ".join(item.get("missing_attrs") or ["size", "length", "material"])
            parts.append(ask["spec"].format(attrs=attrs))
        if not item["quantity"] or item["quantity"] <= 0:
            parts.append(ask["qty"])
        if item["unit"] not in item["valid_units"]:
            parts.append(f"{ask['unit']} ({'/'.join(item['valid_units'])})")
    return f"{item['raw_product_name'] or item['line_id']}: {' '.join(parts)}"


def validate_order(draft, catalog, customers):
    status, customer, candidates = match_customer(draft.get("customer_name"), customers)
    items = [check_item(i, catalog, f"L{n}") for n, i in enumerate(draft.get("items", []), 1)]
    language = draft.get("detected_language") or (customer or {}).get("preferred_language")
    language = language if language in ASK else "English"

    intro, ask_name, ask_date = ASK[language]
    questions = []
    if status != "MATCHED":
        questions.append(ask_name)
    if not draft.get("delivery_date"):
        questions.append(ask_date)
    questions += [item_question(i, language) for i in items if i["status"] != "VALID"]
    if not items:
        questions.append("items")

    customer = customer or {}
    return {
        "customer_id": customer.get("customer_id"),
        "customer_name": customer.get("company") or draft.get("customer_name") or "",
        "customer_contact": customer.get("contact_person", ""),
        "customer_city": customer.get("city", ""),
        "customer_status": status,
        "customer_candidates": candidates,
        "delivery_date": draft.get("delivery_date"),
        "delivery_notes": draft.get("delivery_notes") or "",
        "detected_language": language,
        "items": items,
        "clarification_question": intro + "; ".join(questions) if questions else None,
        "status": "NEEDS_CLARIFICATION" if questions else "READY_FOR_REVIEW",
    }