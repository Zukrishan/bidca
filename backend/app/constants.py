# BC Postal Code Validation
BC_POSTAL_PREFIXES = ['V']

def is_valid_bc_postal_code(postal_code: str) -> bool:
    if not postal_code:
        return False
    cleaned = postal_code.upper().replace(" ", "")
    if len(cleaned) != 6:
        return False
    return cleaned[0] in BC_POSTAL_PREFIXES

# Canadian Provinces
PROVINCES = [
    "British Columbia", "Alberta", "Saskatchewan", "Manitoba", "Ontario",
    "Quebec", "New Brunswick", "Nova Scotia", "Prince Edward Island",
    "Newfoundland and Labrador", "Yukon", "Northwest Territories", "Nunavut"
]

# BC Cities
BC_CITIES = [
    "Vancouver", "Victoria", "Surrey", "Burnaby", "Richmond", "Abbotsford",
    "Coquitlam", "Kelowna", "Langley", "Saanich", "Delta", "Kamloops",
    "Nanaimo", "North Vancouver", "Chilliwack", "Maple Ridge", "New Westminster",
    "Prince George", "Port Coquitlam", "Vernon", "Courtenay", "Penticton",
    "Campbell River", "Mission", "West Vancouver", "Langford", "White Rock"
]

# Categories with subcategories
CATEGORIES = {
    "Electronics": ["Computers", "Smartphones", "Tablets", "Cameras", "Audio", "Gaming", "Accessories"],
    "Vehicles": ["Cars", "Motorcycles", "Boats", "RVs", "Parts & Accessories"],
    "Collectibles & Art": ["Antiques", "Coins", "Stamps", "Trading Cards", "Art", "Memorabilia"],
    "Fashion": ["Men's Clothing", "Women's Clothing", "Shoes", "Bags", "Watches", "Jewelry"],
    "Home & Garden": ["Furniture", "Appliances", "Decor", "Tools", "Outdoor", "Kitchen"],
    "Sports & Outdoors": ["Fitness", "Cycling", "Camping", "Fishing", "Golf", "Winter Sports"],
    "Toys & Games": ["Action Figures", "Board Games", "Video Games", "Dolls", "LEGO"],
    "Books & Media": ["Books", "Music", "Movies", "Magazines"],
    "Jewelry & Watches": ["Fine Jewelry", "Fashion Jewelry", "Luxury Watches", "Vintage"],
    "Musical Instruments": ["Guitars", "Pianos", "Drums", "Wind", "DJ Equipment"],
    "Tools & Equipment": ["Power Tools", "Hand Tools", "Industrial", "Safety Equipment"],
    "Other": ["Miscellaneous"]
}

# Bid Increments based on current price
def get_bid_increment(current_price: float) -> float:
    if current_price < 25:
        return 1
    elif current_price < 100:
        return 5
    elif current_price < 250:
        return 10
    elif current_price < 500:
        return 25
    elif current_price < 1000:
        return 50
    elif current_price < 2500:
        return 100
    elif current_price < 5000:
        return 250
    else:
        return 500

def calculate_positive_percentage(user: dict) -> float:
    total = user.get("total_ratings", 0)
    if total == 0:
        return 100.0
    positive = user.get("positive_ratings", 0)
    return round((positive / total) * 100, 1)


# ---------------------------------------------------------------------------
# Exchange methods (client spec: no payment processing, buyer and seller arrange it)
# ---------------------------------------------------------------------------
EXCHANGE_METHODS = {
    "cash_pickup": "Cash on pickup",
    "etransfer": "Interac e-Transfer",
    "meet_public": "Meet in a public place",
}

LISTING_TITLE_MAX = 120
LISTING_DESCRIPTION_MAX = 5000
LISTING_MAX_IMAGES = 10


def listing_monthly_limit() -> int:
    """Read per call so the limit can be changed through the environment without code changes."""
    import os
    try:
        return max(int(os.environ.get("LISTING_MONTHLY_LIMIT", "30")), 0)
    except ValueError:
        return 30


# ---------------------------------------------------------------------------
# Category-specific fields. Stored in listings.attributes, validated server-side.
# type: "text" | "number" | "select"
# ---------------------------------------------------------------------------
def _text(key, label, required=False, max_length=60, placeholder=None):
    return {"key": key, "label": label, "type": "text", "required": required,
            "max_length": max_length, "placeholder": placeholder}


def _number(key, label, required=False, min=0, max=None, integer=True, unit=None):
    return {"key": key, "label": label, "type": "number", "required": required,
            "min": min, "max": max, "integer": integer, "unit": unit}


def _select(key, label, options, required=False):
    return {"key": key, "label": label, "type": "select", "required": required, "options": options}


def vehicle_year_max() -> int:
    from datetime import date
    return date.today().year + 1


def category_fields(category: str) -> list:
    """Field definitions for a category (year range for vehicles is computed per call)."""
    if category == "Vehicles":
        return [
            _number("year", "Year", required=True, min=1900, max=vehicle_year_max()),
            _text("make", "Make", required=True),
            _text("model", "Model", required=True),
            _number("mileage", "Mileage", min=0, max=2_000_000, unit="km"),
        ]
    return [dict(f) for f in _STATIC_CATEGORY_FIELDS.get(category, [])]


_STATIC_CATEGORY_FIELDS = {
    "Electronics": [_text("brand", "Brand"), _text("model", "Model")],
    "Fashion": [_text("brand", "Brand"), _text("size", "Size", max_length=30)],
    "Jewelry & Watches": [
        _select("material", "Metal or material",
                ["Gold", "Silver", "Platinum", "Stainless steel", "Other"]),
        _text("brand", "Brand"),
    ],
    "Musical Instruments": [_text("brand", "Brand"), _text("model", "Model")],
    "Sports & Outdoors": [_text("brand", "Brand"), _text("size", "Size", max_length=30)],
    "Tools & Equipment": [_text("brand", "Brand"), _text("model", "Model")],
}


def all_category_fields() -> dict:
    return {c: category_fields(c) for c in CATEGORIES if category_fields(c)}


def validate_attributes(category: str, attrs, *, require: bool = True) -> dict:
    """Return the cleaned attributes dict, or raise ValueError with a plain message.

    Unknown keys are rejected. Empty values are dropped. `require=False` (drafts) skips the required check."""
    if attrs is None:
        attrs = {}
    if not isinstance(attrs, dict):
        raise ValueError("Item details must be an object")
    defs = {f["key"]: f for f in category_fields(category)}
    unknown = [k for k in attrs if k not in defs]
    if unknown:
        raise ValueError(f"Unknown item detail: {unknown[0]}")
    out = {}
    for key, f in defs.items():
        raw = attrs.get(key)
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            if f["required"] and require:
                raise ValueError(f"{f['label']} is required for {category}")
            continue
        if f["type"] == "text":
            if not isinstance(raw, str):
                raise ValueError(f"{f['label']} must be text")
            val = " ".join(raw.split())
            if len(val) > f["max_length"]:
                raise ValueError(f"{f['label']} must be {f['max_length']} characters or fewer")
            out[key] = val
        elif f["type"] == "number":
            if isinstance(raw, bool) or not isinstance(raw, (int, float, str)):
                raise ValueError(f"{f['label']} must be a number")
            try:
                num = float(raw)
            except ValueError:
                raise ValueError(f"{f['label']} must be a number")
            if num != num or num in (float("inf"), float("-inf")):
                raise ValueError(f"{f['label']} must be a number")
            if f["integer"]:
                if num != int(num):
                    raise ValueError(f"{f['label']} must be a whole number")
                num = int(num)
            lo, hi = f.get("min"), f.get("max")
            if (lo is not None and num < lo) or (hi is not None and num > hi):
                raise ValueError(f"{f['label']} must be between {lo} and {hi}")
            out[key] = num
        elif f["type"] == "select":
            if raw not in f["options"]:
                raise ValueError(f"{f['label']} must be one of: {', '.join(f['options'])}")
            out[key] = raw
    return out
