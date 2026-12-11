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

CACHE_DURATION = 3600
RETRY_DELAY = 900
REQUEST_TIMEOUT = 15

CACHE_FILE = "/tmp/agrismart_weather_cache.json"

REDIS_URL = os.getenv("UPSTASH_REDIS_REST_URL")
REDIS_TOKEN = os.getenv("UPSTASH_REDIS_REST_TOKEN")

REDIS_KEY = "agrismart:weather:v1"

_weather_cache = {}
_weather_lock = threading.Lock()
_next_api_attempt = 0


# -------------------------------
# UPSTASH REDIS
# -------------------------------

def redis_command(command, *args):

    if not REDIS_URL or not REDIS_TOKEN:
        return None

    try:
        url = REDIS_URL.rstrip("/") + "/" + "/".join(
            requests.utils.quote(str(x), safe="")
            for x in (command, *args)
        )

        response = requests.get(
            url,
            headers={
                "Authorization": "Bearer " + REDIS_TOKEN
            },
            timeout=5
        )

        response.raise_for_status()

        result = response.json()

        if result.get("error"):
            raise ValueError(result["error"])

        return result.get("result")

    except Exception as error:
        print("Redis Error:", repr(error))
        return None


def redis_save():

    try:
        payload = json.dumps(_weather_cache)

        if not REDIS_URL or not REDIS_TOKEN:
            return False

        url = REDIS_URL.rstrip("/") + "/set/" + REDIS_KEY

        response = requests.post(
            url,
            headers={
                "Authorization": "Bearer " + REDIS_TOKEN,
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=5
        )

        response.raise_for_status()

        return True

    except Exception as error:
        print("Redis Save Error:", repr(error))
        return False


def redis_load():

    global _weather_cache

    try:
        result = redis_command("get", REDIS_KEY)

        if result:
            saved_data = json.loads(result)

            if isinstance(saved_data, dict):
                _weather_cache.update(saved_data)

                print("Upstash Weather Cache Loaded")

                return True

    except Exception as error:
        print("Redis Load Error:", repr(error))

    return False


# -------------------------------
# LOCAL CACHE FALLBACK
# -------------------------------

def load_cache():

    global _weather_cache

    redis_load()

    try:
        if os.path.exists(CACHE_FILE):

            with open(CACHE_FILE, "r") as file:
                saved_data = json.load(file)

            if isinstance(saved_data, dict):

                for district, entry in saved_data.items():
                    if district not in _weather_cache:
                        _weather_cache[district] = entry

            print("Local Weather Cache Loaded")

    except Exception as error:
        print("Local Cache Load Error:", repr(error))


def save_cache():

    try:
        temp_file = CACHE_FILE + ".tmp"

        with open(temp_file, "w") as file:
            json.dump(_weather_cache, file)

        os.replace(temp_file, CACHE_FILE)

    except Exception as error:
        print("Local Cache Save Error:", repr(error))


# -------------------------------
# CACHE FUNCTIONS
# -------------------------------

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

            print("Fresh Cache Used:", district)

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

        print("Previous Weather Used:", district)

        return result

    except (KeyError, TypeError, AttributeError):
        return None


# -------------------------------
# WEATHER API
# -------------------------------

def get_weather(district):

    global _next_api_attempt

    if district not in DISTRICTS:

        return {
            "success": False,
            "error": "Invalid district"
        }

    cached = get_cached_weather(district)

    if cached:
        return cached

    with _weather_lock:

        cached = get_cached_weather(district)

        if cached:
            return cached

        if time.time() < _next_api_attempt:

            stale = get_stale_weather(district)

            if stale:
                return stale

            return {
                "success": False,
                "error": "Weather API temporarily unavailable."
            }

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

            response = requests.get(
                API_URL,
                params=params,
                headers={
                    "User-Agent": "AgriSmartAI/1.0"
                },
                timeout=REQUEST_TIMEOUT
            )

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

                print("Weather API Rate Limited")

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
                raise ValueError("Incomplete district response")

            updated_cache = {}
            current_time = time.time()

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
                        "Incomplete weather data: " + name
                    )

                dates = daily.get("time", [])
                max_temps = daily.get("temperature_2m_max", [])
                min_temps = daily.get("temperature_2m_min", [])
                rainfalls = daily.get("precipitation_sum", [])

                if not dates:
                    raise ValueError(
                        "Forecast missing: " + name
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

            if len(updated_cache) != len(DISTRICTS):
                raise ValueError("Incomplete district weather data")

            _weather_cache.update(updated_cache)

            # Save to Redis and local fallback
            redis_save()
            save_cache()

            _next_api_attempt = 0

            print("All District Weather Updated Successfully")

            return _weather_cache[district]["data"].copy()

        except Exception as error:

            _next_api_attempt = time.time() + RETRY_DELAY

            print("Weather API Error:", repr(error))

            stale = get_stale_weather(district)

            if stale:
                return stale

            return {
                "success": False,
                "error": "Weather service temporarily unavailable."
            }


# Load cache on application start
load_cache()
