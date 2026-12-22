"""Master dataset from T1 Data: 84 fastener products and 12 B2B customers."""

from typing import Any

REFERENCE_DATE = "2026-12-22"  # Tuesday, 22 December 2026


def _build_products() -> list[dict[str, Any]]:
    products: list[dict[str, Any]] = []

    # 1. Hex Bolts (33 SKUs: 3 materials x 11 size/length combos)
    hb_specs = [
        ("MS", "Mild Steel", "4.6", "Zinc Plated"),
        ("HT", "Carbon Steel", "8.8", "Black Oxide"),
        ("SS", "Stainless Steel", "SS304", "Plain"),
    ]
    hb_sizes = [
        ("M6", 25), ("M6", 40),
        ("M8", 30), ("M8", 50),
        ("M10", 40), ("M10", 50), ("M10", 75),
        ("M12", 50), ("M12", 75),
        ("M16", 75), ("M16", 100),
    ]
    for mat_code, material, grade, finish in hb_specs:
        for size, length_mm in hb_sizes:
            products.append({
                "sku": f"HB-{mat_code}-{size}-{length_mm}",
                "item_name": f"Hex Bolt {size} x {length_mm} mm {mat_code} {grade}",
                "category": "Hex Bolt",
                "material": material,
                "grade": grade,
                "finish": finish,
                "size": size,
                "length_mm": length_mm,
                "standard": "IS 1364",
                "valid_units": ["nos", "box", "kg"],
                "pieces_per_box_or_pkt": 100,
                "common_nicknames": ["hex bolt", "bolt", "shatkon bolt"],
            })

    # 2. Hex Nuts & Plain Washers (30 SKUs: 3 materials x 5 sizes x 2 categories)
    nw_specs = [
        ("MS", "Mild Steel", "4.6", "4.6", "Zinc Plated"),
        ("HT", "Carbon Steel", "8", "8.8", "Black Oxide"),
        ("SS", "Stainless Steel", "SS304", "SS304", "Plain"),
    ]
    nw_sizes = ["M6", "M8", "M10", "M12", "M16"]
    for mat_code, material, nut_grade, washer_grade, finish in nw_specs:
        for size in nw_sizes:
            products.append({
                "sku": f"HN-{mat_code}-{size}",
                "item_name": f"Hex Nut {size} {mat_code}",
                "category": "Hex Nut",
                "material": material,
                "grade": nut_grade,
                "finish": finish,
                "size": size,
                "length_mm": None,
                "standard": "IS 1364",
                "valid_units": ["nos", "box", "kg"],
                "pieces_per_box_or_pkt": 200,
                "common_nicknames": ["nut", "hex nut"],
            })
            products.append({
                "sku": f"PW-{mat_code}-{size}",
                "item_name": f"Plain Washer {size} {mat_code}",
                "category": "Plain Washer",
                "material": material,
                "grade": washer_grade,
                "finish": finish,
                "size": size,
                "length_mm": None,
                "standard": "IS 2016",
                "valid_units": ["nos", "kg", "pkt"],
                "pieces_per_box_or_pkt": 500,
                "common_nicknames": ["washer", "flat washer", "vasher"],
            })

    # 3. Spring Washers (4 SKUs)
    for size in ["M6", "M8", "M10", "M12"]:
        products.append({
            "sku": f"SW-MS-{size}",
            "item_name": f"Spring Washer {size}",
            "category": "Spring Washer",
            "material": "Spring Steel",
            "grade": "",
            "finish": "Zinc Plated",
            "size": size,
            "length_mm": None,
            "standard": "IS 3063",
            "valid_units": ["nos", "kg", "pkt"],
            "pieces_per_box_or_pkt": 500,
            "common_nicknames": ["spring washer", "lock washer"],
        })

    # 4. Allen Bolts / Socket Head Cap Screws (6 SKUs)
    for size, length_mm in [("M5", 16), ("M5", 25), ("M6", 20), ("M6", 30), ("M8", 25), ("M8", 40)]:
        products.append({
            "sku": f"AL-{size}-{length_mm}",
            "item_name": f"Socket Head Cap Screw {size} x {length_mm} mm 12.9",
            "category": "Allen Bolt",
            "material": "Alloy Steel",
            "grade": "12.9",
            "finish": "Black Oxide",
            "size": size,
            "length_mm": length_mm,
            "standard": "IS 2269",
            "valid_units": ["nos", "box"],
            "pieces_per_box_or_pkt": 100,
            "common_nicknames": ["allen bolt", "allen key bolt", "LN key bolt"],
        })

    # 5. Self Drilling Screws (4 SKUs)
    for size, length_mm in [("8G", 25), ("8G", 38), ("10G", 50), ("10G", 75)]:
        products.append({
            "sku": f"SD-{size}-{length_mm}",
            "item_name": f"Self Drilling Screw {size} x {length_mm} mm",
            "category": "Self Drilling Screw",
            "material": "Carbon Steel",
            "grade": "C1022",
            "finish": "Zinc Plated",
            "size": size,
            "length_mm": length_mm,
            "standard": "DIN 7504",
            "valid_units": ["nos", "box", "pkt"],
            "pieces_per_box_or_pkt": 1000,
            "common_nicknames": ["SDS", "roofing screw", "self screw"],
        })

    # 6. Anchor Bolts (3 SKUs)
    for size, length_mm in [("M8", 75), ("M10", 100), ("M12", 120)]:
        products.append({
            "sku": f"AN-{size}-{length_mm}",
            "item_name": f"Wedge Anchor {size} x {length_mm} mm",
            "category": "Anchor Bolt",
            "material": "Carbon Steel",
            "grade": "5.8",
            "finish": "Zinc Plated",
            "size": size,
            "length_mm": length_mm,
            "standard": "ETA",
            "valid_units": ["nos", "box"],
            "pieces_per_box_or_pkt": 50,
            "common_nicknames": ["anchor", "anchor fastener"],
        })

    # 7. Threaded Rods (4 SKUs)
    for size in ["M8", "M10", "M12", "M16"]:
        products.append({
            "sku": f"TR-{size}-1000",
            "item_name": f"Threaded Rod {size} x 1 mtr",
            "category": "Threaded Rod",
            "material": "Mild Steel",
            "grade": "4.6",
            "finish": "Zinc Plated",
            "size": size,
            "length_mm": 1000,
            "standard": "DIN 975",
            "valid_units": ["nos", "mtr"],
            "pieces_per_box_or_pkt": 1,
            "common_nicknames": ["stud", "full thread rod", "gutka rod"],
        })

    return products


PRODUCTS: list[dict[str, Any]] = _build_products()

CUSTOMERS: list[dict[str, Any]] = [
    {"customer_id": "C001", "company": "Sri Balaji Engineering Works", "contact_person": "Ramesh", "city": "Hyderabad", "preferred_language": "Telugu"},
    {"customer_id": "C002", "company": "Gupta Hardware Stores", "contact_person": "Sunil Gupta", "city": "Hyderabad", "preferred_language": "Hindi"},
    {"customer_id": "C003", "company": "Vijaya Fabricators", "contact_person": "Vijaya Lakshmi", "city": "Vijayawada", "preferred_language": "Telugu"},
    {"customer_id": "C004", "company": "Deccan Structurals Pvt Ltd", "contact_person": "Imran Khan", "city": "Hyderabad", "preferred_language": "English"},
    {"customer_id": "C005", "company": "Shree Ganesh Traders", "contact_person": "Mahesh Patil", "city": "Pune", "preferred_language": "Hindi"},
    {"customer_id": "C006", "company": "Coastal Marine Services", "contact_person": "Joseph Mathew", "city": "Visakhapatnam", "preferred_language": "English"},
    {"customer_id": "C007", "company": "Lakshmi Agro Industries", "contact_person": "Venkat Rao", "city": "Guntur", "preferred_language": "Telugu"},
    {"customer_id": "C008", "company": "Metro Infra Projects", "contact_person": "Anil Sharma", "city": "Bengaluru", "preferred_language": "English"},
    {"customer_id": "C009", "company": "Sharma Steel House", "contact_person": "Deepak Sharma", "city": "Nagpur", "preferred_language": "Hindi"},
    {"customer_id": "C010", "company": "Precision Auto Components", "contact_person": "Karthik S", "city": "Chennai", "preferred_language": "English"},
    {"customer_id": "C011", "company": "Sai Ram Electricals", "contact_person": "Sai Kiran", "city": "Warangal", "preferred_language": "Telugu"},
    {"customer_id": "C012", "company": "National Pump Works", "contact_person": "Harish Jain", "city": "Ahmedabad", "preferred_language": "Hindi"},
]

