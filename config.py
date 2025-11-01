import os

# ==========================
# Configuration for API Keys
# ==========================

# You can either hardcode your API key below
# or set it in your system environment variable as DATA_GOV_API_KEY

API_KEY = os.getenv("DATA_GOV_API_KEY", "paste_your_data_gov_in_api_key_here")

# ==========================
# Resource IDs
# ==========================

# Crop production (State-wise) dataset
# Example: https://data.gov.in/resource/79b464db66ec23bdd000001df3f260d6fb648cb7bc0b8081a84f29a
CROP_STATE_RESOURCE_ID = os.getenv(
    "CROP_STATE_RESOURCE_ID",
    "579b464db66ec23bdd000001df3f260d6fb648cb7bc0b8081a84f29a"
)

# Crop production (District-wise) dataset
# You can find one like this from the Ministry of Agriculture datasets
CROP_DISTRICT_RESOURCE_ID = os.getenv(
    "CROP_DISTRICT_RESOURCE_ID",
    "your_district_level_crop_resource_id_here"
)

# Rainfall dataset (Monthly Rainfall by State or District)
# Example (IMD Monthly Rainfall): https://data.gov.in/resource/4e10ab5a-bf9c-4c58-8102-6d75e8e4a3b3
RAIN_MONTHLY_RESOURCE_ID = os.getenv(
    "RAIN_MONTHLY_RESOURCE_ID",
    "your_rainfall_resource_id_here"
)

# ==========================
# Cache directory
# ==========================
CACHE_DIR = "cache"

# Make sure cache folder exists (for storing data temporarily)
os.makedirs(CACHE_DIR, exist_ok=True)

# ==========================
# Base API URL pattern
# ==========================
BASE_URL = "https://api.data.gov.in/resource/{resource_id}?api-key={api_key}&format=json&limit={limit}"
DEFAULT_LIMIT = 10000

print("✅ Config loaded successfully!")
print(f"Using API Key: {API_KEY[:5]}***** (hidden)")
print(f"Crop State Resource: {CROP_STATE_RESOURCE_ID}")
print(f"Rainfall Resource: {RAIN_MONTHLY_RESOURCE_ID}")
