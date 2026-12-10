import requests
import time
from datetime import datetime

# Tamil Nadu District Coordinates
DISTRICTS = {
    "Coimbatore": (11.0168, 76.9558),
    "Erode": (11.3410, 77.7172),
    "Salem": (11.6643, 78.1460),
    "Madurai": (9.9252, 78.1198),
    "Tiruppur": (11.1085, 77.3411)
}

# Weather cache
_weather_cache = {}

CACHE_DURATION = 1800  # 30 minutes

# API configuration
API_URL = "https://api.open-meteo.com/v1/forecast"

def get_weather(district):

    if district not in DISTRICTS:
        return {
            "success": False,
            "error": "Invalid district"
        }

    current_time = time.time()

    # Check fresh cache
    if district in _weather_cache:

        cached_data, cached_time = _weather_cache[district]

        if current_time - cached_time < CACHE_DURATION:
            print("Weather Cache Used:", district)
            return cached_data

    latitude, longitude = DISTRICTS[district]

    params = {
        "latitude": latitude,
        "longitude": longitude,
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

    try:

        # Retry API request once if rate limited
        response = requests.get(
            API_URL,
            params=params,
            timeout=15
        )

        if response.status_code == 429:

            print("Weather API Rate Limited. Retrying...")

            time.sleep(2)

            response = requests.get(
                API_URL,
                params=params,
                timeout=15
            )

        response.raise_for_status()

        data = response.json()

        current = data.get("current", {})
        daily = data.get("daily", {})

        dates = daily.get("time", [])
        max_temps = daily.get("temperature_2m_max", [])
        min_temps = daily.get("temperature_2m_min", [])
        rainfalls = daily.get("precipitation_sum", [])

        if not dates or not current:
            raise ValueError("Incomplete weather data")

        # Build 7-day forecast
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
            "district": district,
            "temperature": current.get("temperature_2m"),
            "humidity": current.get("relative_humidity_2m"),
            "rainfall": current.get("precipitation"),
            "forecast": forecast,
            "updated_at": datetime.now().strftime(
                "%d-%m-%Y %I:%M %p"
            ),
            "cached": False
        }

        # Save successful response
        _weather_cache[district] = (
            weather_data,
            time.time()
        )

        print("Weather API Success:", district)

        return weather_data

    except (
        requests.exceptions.RequestException,
        ValueError,
        KeyError,
        TypeError
    ) as error:

        print("Weather API Error:", repr(error))

        # Use previous cached data if API fails
        if district in _weather_cache:

            cached_data, cached_time = _weather_cache[district]

            fallback_data = cached_data.copy()
            fallback_data["cached"] = True

            print("Using Previous Weather Data:", district)

            return fallback_data

        return {
            "success": False,
            "error": "Weather service temporarily unavailable. Please try again later."
        }
