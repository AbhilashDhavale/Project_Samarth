# harmonize.py
import re

# Minimal canonical maps (extend as needed)
STATE_CANONICAL = {
    "maharashtra": "Maharashtra",
    "maha": "Maharashtra",
    "punjab": "Punjab",
    "tamil nadu": "Tamil Nadu",
    "tamilnadu": "Tamil Nadu",
    "andhra pradesh": "Andhra Pradesh",
    "andhrapradesh": "Andhra Pradesh",
    "karnataka": "Karnataka",
    "haryana": "Haryana",
    "bihar": "Bihar",
    "uttar pradesh": "Uttar Pradesh",
    "up": "Uttar Pradesh",
    "rajasthan": "Rajasthan",
    "gujarat": "Gujarat",
    # add more
}

def canonical_state(name):
    if not isinstance(name, str):
        return name
    key = re.sub(r'[^a-z0-9 ]','', name.lower()).strip()
    return STATE_CANONICAL.get(key, name.title())

def canonical_crop(name):
    if not isinstance(name, str):
        return name
    return name.strip().title()
