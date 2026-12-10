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

# Weather Cache Settings
CACHE_DURATION = 3600
RETRY_DELAY = 900
REQUEST_TIMEOUT = 15

CACHE_FILE = "/tmp/agrismart_weather_cache.json"

_weather_cache = {}
_weather_lock = threading.Lock()

_next_api_attempt = 0


def load_cache():
    global _weather_cache

    try:
        if os.path.exists(CACHE_FILE):
            with open(CACHE_FILE, "r") as file:
                saved_data = json.load(file)

            if isinstance(saved_data, dict):
                _weather_cache.update(saved_data)

            print("Weather Cache Loaded Successfully")

    except Exception as error:
        print("Cache Load Error:", repr(error))


def save_cache():
    try:
        temp_file = CACHE_FILE + ".tmp"

        with open(temp_file, "w") as file:
            json.dump(_weather_cache, file)

        os.replace(temp_file, CACHE_FILE)

    except Exception as error:
        print("Cache Save Error:", repr(error))


def get_cached_weather(district):
    entry = _weather_cache.get(district)

    if not entry:
        return None

    try:
        cached_time = float(entry["timestamp"])
        cached_data = entry["data"]

        if time.time() - cached_time < CACHE_DURATION:

            result = cached_data.copy()
            result["cached"] = True
            result["stale"] = False

            print("Fresh Weather Cache Used:", district)

            return result

    except (KeyError, TypeError, ValueError):
        return None

    return None


def get_stale_weather(district):
    entry = _weather_cache.get(district)

    if not entry:
        return None

    try:
        result = entry["data"].copy()

        result["success"] = True
        result["cached"] = True
        result["stale"] = True

        print("Using Previous Weather Data:", district)

        return result

    except (KeyError, TypeError, AttributeError):
        return None


def get_weather(district):
    global _next_api_attempt

    if district not in DISTRICTS:
        return {
            "success": False,
            "error": "Invalid district"
        }

    # 1. Check fresh cache
    cached = get_cached_weather(district)

    if cached:
        return cached

    with _weather_lock:

        # 2. Check cache again
        cached = get_cached_weather(district)

        if cached:
            return cached

        # 3. Check API cooldown
        if time.time() < _next_api_attempt:

            stale = get_stale_weather(district)

            if stale:
                return stale

            return {
                "success": False,
                "error": "Weather API temporarily unavailable."
            }

        try:
            print("Fetching Live Weather For All Districts...")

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
                timeout=REQUEST_TIMEOUT
            )

            # 4. Handle API Rate Limit
            if response.status_code == 429:

                retry_after = response.headers.get("Retry-After")

                try:
                    delay = max(
                        RETRY_DELAY,
                        int(retry_after)
                    ) if retry_after else RETRY_DELAY

                except (ValueError, TypeError):
                    delay = RETRY_DELAY

                _next_api_attempt = time.time() + delay

                print("Weather API Rate Limited (429)")
                print("Next API Attempt In:", delay, "seconds")

                stale = get_stale_weather(district)

                if stale:
                    return stale

                return {
                    "success": False,
                    "error": "Weather API rate limit reached."
                }

            response.raise_for_status()

            data = response.json()

            if isinstance(data, dict):
                data = [data]

            if not isinstance(data, list):
                raise ValueError("Invalid weather response")

            if len(data) != len(DISTRICTS):
                raise ValueError("Incomplete district weather response")

            updated_cache = {}
            current_time = time.time()

            # 5. Process all district data
            for (name, coordinates), district_data in zip(
                DISTRICTS.items(), data
            ):

                current = district_data.get("current", {})
                daily = district_data.get("daily", {})

                temperature = current.get("temperature_2m")
                humidity = current.get("relative_humidity_2m")
                rainfall = current.get("precipitation")

                if (
                    temperature is None
                    or humidity is None
                    or rainfall is None
                ):
                    raise ValueError(
                        "Incomplete current weather data: " + name
                    )

                dates = daily.get("time", [])
                max_temps = daily.get("temperature_2m_max", [])
                min_temps = daily.get("temperature_2m_min", [])
                rainfalls = daily.get("precipitation_sum", [])

                if not dates:
                    raise ValueError(
                        "Forecast data missing: " + name
                    )

                forecast = []

                for i, date in enumerate(dates):

                    forecast.append({
                        "date": date,

                        "max_temp": (
                            max_temps[i]
                            if i < len(max_temps) else None
                        ),

                        "min_temp": (
                            min_temps[i]
                            if i < len(min_temps) else None
                        ),

                        "rainfall": (
                            rainfalls[i]
                            if i < len(rainfalls) else None
                        )
                    })

                weather_data = {
                    "success": True,
                    "district": name,
                    "temperature": temperature,
                    "humidity": humidity,
                    "rainfall": rainfall,
                    "forecast": forecast,

                    "updated_at": datetime.now(
                        ZoneInfo("Asia/Kolkata")
                    ).strftime("%d-%m-%Y %I:%M %p"),

                    "cached": False,
                    "stale": False
                }

                updated_cache[name] = {
                    "data": weather_data,
                    "timestamp": current_time
                }

            # 6. Update only after all districts succeed
            if len(updated_cache) != len(DISTRICTS):
                raise ValueError("Incomplete district weather data")

            _weather_cache.update(updated_cache)

            save_cache()

            _next_api_attempt = 0

            print("--------------------------------")
            print("All District Weather Updated Successfully")
            print("--------------------------------")

            return _weather_cache[district]["data"].copy()

        except Exception as error:

            _next_api_attempt = time.time() + RETRY_DELAY

            print("Weather API Error:", repr(error))

            # 7. Use previous data if API fails
            stale = get_stale_weather(district)

            if stale:
                return stale

            return {
                "success": False,
                "error": "Weather service temporarily unavailable."
            }


# Load cache on application start
load_cache()
