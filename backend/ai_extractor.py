"""Gemini READS the messy input. It never decides what is valid."""
import json

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL
from seed_data import REFERENCE_DATE

PROMPT = f"""You read orders for an industrial fastener distributor.
Messages may be English, Hindi, Telugu or mixed, typed, photographed or PDF.
Today is Tuesday {REFERENCE_DATE}. Resolve relative dates from it.

Rules:
- Never guess. Use null or "" for anything not stated.
- Write product names in English and keep every stated size, length and material.
- Keep the unit exactly as written, even if it looks wrong.
- If a line is unreadable, or it is unclear whether a follow-up replaces or adds
  a quantity, explain it in "doubt". Otherwise "doubt" is "".

Return JSON only:
{{"customer_name": null, "delivery_date": "YYYY-MM-DD or null", "delivery_notes": "",
"detected_language": "English|Hindi|Telugu",
"items": [{{"raw_product_name": "", "sku": null, "quantity": null, "unit": "", "notes": "", "doubt": ""}}]}}"""


class AIError(Exception):
    pass


def _ask(contents):
    if not GEMINI_API_KEY:
        raise AIError("GEMINI_API_KEY is missing in backend/.env")
    try:
        client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(timeout=60000))
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=PROMPT, response_mime_type="application/json", temperature=0
            ),
        )
        result = json.loads(response.text)
        result["items"]  # fail here if the shape is wrong
        return result
    except Exception as error:
        print("AI ERROR:", error)
        raise AIError("Could not read the order. Please try again.") from error


def extract(text, file_bytes=None, mime=None):
    contents = [f"Customer message:\n{text}" if text else "Read the order in this file."]
    if file_bytes:
        contents.append(types.Part.from_bytes(data=file_bytes, mime_type=mime))
    return _ask(contents)


def apply_followup(order, text):
    keys = ("customer_name", "delivery_date", "delivery_notes", "detected_language")
    current = {k: order.get(k) for k in keys}
    current["items"] = [
        {
            "raw_product_name": i.get("raw_product_name"),
            "sku": i.get("sku"),
            "quantity": i.get("quantity"),
            "unit": i.get("unit"),
            "notes": i.get("notes", ""),
            "doubt": i["issue"] if i.get("status") == "UNREADABLE" else "",
        }
        for i in order.get("items", [])
    ]
    return _ask([
        f"Current order:\n{json.dumps(current)}\n\nFollow-up message:\n{text}\n\n"
        "Return the full updated order. Change, add or remove only what the message says. "
        "Keep other lines and their sku. If a product changes, set its sku to null."
    ])