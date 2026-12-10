import requests
import time
import threading
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

# Tamil Nadu District Coordinates
DISTRICTS = {
    "Coimbatore": (11.0168, 76.9558),
    "Erode": (11.3410, 77.7172),
    "Salem": (11.6643, 78.1460),
    "Madurai": (9.9252, 78.1198),
    "Tiruppur": (11.1085, 77.3411)
}

API_URL = "https://api.open-meteo.com/v1/forecast"

CACHE_DURATION = 1800  # 30 minutes

# Persistent cache file for Render
CACHE_FILE = "/tmp/agrismart_weather_cache.json"

# In-memory cache
_weather_cache = {}

# Prevent simultaneous requests
_weather_lock = threading.Lock()


def load_cache():

    global _weather_cache

    try:
        if os.path.exists(CACHE_FILE):

            with open(CACHE_FILE, "r") as file:
                saved_data = json.load(file)

            _weather_cache.update(saved_data)

            print("Weather Cache Loaded Successfully")

    except Exception as error:
        print("Cache Load Error:", error)


def save_cache():

    try:
        temp_file = CACHE_FILE + ".tmp"

        with open(temp_file, "w") as file:
            json.dump(_weather_cache, file)

        os.replace(temp_file, CACHE_FILE)

    except Exception as error:
        print("Cache Save Error:", error)


def get_cached_weather(district):

    entry = _weather_cache.get(district)

    if not entry:
        return None

    cached_data = entry["data"]
    cached_time = entry["timestamp"]

    if time.time() - cached_time < CACHE_DURATION:

        result = cached_data.copy()
        result["cached"] = True

        print("Weather Cache Used:", district)

        return result

    return None


def get_stale_weather(district):

    entry = _weather_cache.get(district)

    if entry:

        result = entry["data"].copy()
        result["cached"] = True

        print("Using Previous Weather Data:", district)

        return result

    return None


def get_weather(district):

    if district not in DISTRICTS:

        return {
            "success": False,
            "error": "Invalid district"
        }

    # First cache check
    cached = get_cached_weather(district)

    if cached:
        return cached

    # Prevent duplicate API requests
    with _weather_lock:

        # Check cache again
        cached = get_cached_weather(district)

        if cached:
            return cached

        try:

            print("Fetching Weather For All Districts...")

            latitudes = ",".join(
                str(coords[0])
                for coords in DISTRICTS.values()
            )

            longitudes = ",".join(
                str(coords[1])
                for coords in DISTRICTS.values()
            )

            params = {
                "latitude": latitudes,
                "longitude": longitudes,
                "current": (
                    "temperature_2m,"
                    "relative_humidity_2m,"
                    "precipitation"
                ),
                "daily": (
                    "temperature_2m_max,"
                    "temperature_2m_min,"
                    "precipitation_sum"
                ),
                "forecast_days": 7,
                "timezone": "Asia/Kolkata"
            }

            headers = {
                "User-Agent": "AgriSmartAI/1.0"
            }

            response = requests.get(
                API_URL,
                params=params,
                headers=headers,
                timeout=20
            )

            # Do not repeatedly retry rate limits
            if response.status_code == 429:

                print("Weather API Rate Limited (429)")

                stale = get_stale_weather(district)

                if stale:
                    return stale

                return {
                    "success": False,
                    "error": (
                        "Weather API is temporarily rate limited. "
                        "Please try again later."
                    )
                }

            response.raise_for_status()

            data = response.json()

            if isinstance(data, dict):
                data = [data]

            if not isinstance(data, list):
                raise ValueError("Invalid weather response")

            if len(data) != len(DISTRICTS):
                raise ValueError(
                    "Incomplete district weather response"
                )

            updated_count = 0

            for (name, coordinates), district_data in zip(
                DISTRICTS.items(), data
            ):

                current = district_data.get("current", {})
                daily = district_data.get("daily", {})

                dates = daily.get("time", [])
                max_temps = daily.get(
                    "temperature_2m_max", []
                )
                min_temps = daily.get(
                    "temperature_2m_min", []
                )
                rainfalls = daily.get(
                    "precipitation_sum", []
                )

                if not current or not dates:
                    continue

                forecast = []

                for i, date in enumerate(dates):

                    forecast.append({
                        "date": date,

                        "max_temp": (
                            max_temps[i]
                            if i < len(max_temps)
                            else None
                        ),

                        "min_temp": (
                            min_temps[i]
                            if i < len(min_temps)
                            else None
                        ),

                        "rainfall": (
                            rainfalls[i]
                            if i < len(rainfalls)
                            else None
                        )
                    })

                weather_data = {
                    "success": True,
                    "district": name,

                    "temperature": current.get(
                        "temperature_2m"
                    ),

                    "humidity": current.get(
                        "relative_humidity_2m"
                    ),

                    "rainfall": current.get(
                        "precipitation"
                    ),

                    "forecast": forecast,

                    "updated_at": datetime.now(
                        ZoneInfo("Asia/Kolkata")
                    ).strftime("%d-%m-%Y %I:%M %p"),

                    "cached": False
                }

                _weather_cache[name] = {
                    "data": weather_data,
                    "timestamp": time.time()
                }

                updated_count += 1

                print("Weather Updated:", name)

            if updated_count == 0:
                raise ValueError("No district data received")

            # Save all five districts
            save_cache()

            if district in _weather_cache:

                print("Weather API Success:", district)

                return _weather_cache[district]["data"]

            raise ValueError(
                "Requested district data unavailable"
            )

        except Exception as error:

            print("Weather API Error:", repr(error))

            # Use previously available data
            stale = get_stale_weather(district)

            if stale:
                return stale

            return {
                "success": False,
                "error": (
                    "Weather service temporarily unavailable. "
                    "Please try again later."
                )
            }


# Load previous cache when application starts
load_cache()
