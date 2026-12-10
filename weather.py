import requests
import time
import threading

# Five Tamil Nadu Districts
DISTRICTS = {
    "Coimbatore": (11.0168, 76.9558),
    "Erode": (11.3410, 77.7172),
    "Salem": (11.6643, 78.1460),
    "Madurai": (9.9252, 78.1198),
    "Tiruppur": (11.1085, 77.3411)
}

CACHE_DURATION = 600  # 10 minutes

weather_cache = {}
weather_lock = threading.Lock()

def get_weather(district):

    if district not in DISTRICTS:
        return {"error": "District not found"}

    latitude, longitude = DISTRICTS[district]

    # Check cache
    with weather_lock:

        cached = weather_cache.get(district)

        if cached:
            if time.time() - cached["time"] < CACHE_DURATION:
                return cached["data"]

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,precipitation",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum",
        "forecast_days": 7,
        "timezone": "Asia/Kolkata"
    }

    try:

        response = requests.get(
            url,
            params=params,
            timeout=15
        )

        response.raise_for_status()

        data = response.json()

        result = {
            "district": district,
            "temperature": data["current"]["temperature_2m"],
            "humidity": data["current"]["relative_humidity_2m"],
            "rainfall": data["current"]["precipitation"],
            "forecast": data["daily"]
        }

        with weather_lock:

            weather_cache[district] = {
                "time": time.time(),
                "data": result
            }

        return result

    except (requests.RequestException, KeyError, ValueError) as error:

        print("Weather API Error:", error)

        # Return previous cached data if available
        if cached:
            return cached["data"]

        return {
            "error": "Weather service temporarily unavailable. Please try again later."
        }


if __name__ == "__main__":

    for district in DISTRICTS:

        result = get_weather(district)

        print("\nDistrict:", district)
        print(result)
