import requests
import time
import threading
from datetime import datetime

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

# Separate cache for each district
_weather_cache = {}

# Prevent simultaneous API requests
_weather_lock = threading.Lock()


def get_weather(district):

    if district not in DISTRICTS:
        return {
            "success": False,
            "error": "Invalid district"
        }

    current_time = time.time()

    # Check cache first
    if district in _weather_cache:

        cached_data, cached_time = _weather_cache[district]

        if current_time - cached_time < CACHE_DURATION:
            print("Weather Cache Used:", district)
            return cached_data

    # Lock prevents multiple simultaneous API calls
    with _weather_lock:

        current_time = time.time()

        # Check cache again after acquiring lock
        if district in _weather_cache:

            cached_data, cached_time = _weather_cache[district]

            if current_time - cached_time < CACHE_DURATION:
                print("Weather Cache Used:", district)
                return cached_data

        try:

            print("Fetching Weather For All Districts...")

            # One API request for all five districts
            latitudes = ",".join(
                str(value[0]) for value in DISTRICTS.values()
            )

            longitudes = ",".join(
                str(value[1]) for value in DISTRICTS.values()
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
                timeout=20
            )

            response.raise_for_status()

            data = response.json()

            # Multiple locations return multiple results
            if isinstance(data, dict):
                data = [data]

            if len(data) != len(DISTRICTS):
                raise ValueError(
                    "Incomplete district weather response"
                )

            # Store weather data for all districts
            for (name, coordinates), district_data in zip(
                DISTRICTS.items(), data
            ):

                current = district_data.get("current", {})
                daily = district_data.get("daily", {})

                dates = daily.get("time", [])
                max_temps = daily.get("temperature_2m_max", [])
                min_temps = daily.get("temperature_2m_min", [])
                rainfalls = daily.get("precipitation_sum", [])

                if not current or not dates:
                    continue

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
                    "updated_at": datetime.now().strftime(
                        "%d-%m-%Y %I:%M %p"
                    ),
                    "cached": False
                }

                _weather_cache[name] = (
                    weather_data,
                    time.time()
                )

                print("Weather Updated:", name)

            # Return requested district
            if district in _weather_cache:
                print("Weather API Success:", district)
                return _weather_cache[district][0]

            raise ValueError("Requested district data unavailable")

        except (
            requests.exceptions.RequestException,
            ValueError,
            KeyError,
            TypeError
        ) as error:

            print("Weather API Error:", repr(error))

            # Use old cached data if available
            if district in _weather_cache:

                cached_data, cached_time = _weather_cache[district]

                fallback_data = cached_data.copy()
                fallback_data["cached"] = True

                print("Using Previous Weather Data:", district)

                return fallback_data

            return {
                "success": False,
                "error": (
                    "Weather service temporarily unavailable. "
                    "Please try again later."
                )
            }
