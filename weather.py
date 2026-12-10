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

CACHE_DURATION = 600       # 10 minutes
ERROR_COOLDOWN = 120       # 2 minutes

weather_cache = {}
weather_lock = threading.Lock()

api_cooldown_until = 0


def get_weather(district):

    global api_cooldown_until

    if district not in DISTRICTS:
        return {"error": "District not found"}

    # Lock prevents simultaneous duplicate API requests
    with weather_lock:

        current_time = time.time()

        cached = weather_cache.get(district)

        # Return fresh cached data
        if cached:
            if current_time - cached["time"] < CACHE_DURATION:
                return cached["data"]

        # Avoid repeated API requests after an error
        if current_time < api_cooldown_until:

            if cached:
                return cached["data"]

            return {
                "error": "Weather API temporarily unavailable. Please try again later."
            }

        # Fetch all five districts in ONE request
        latitude = ",".join(
            str(coords[0]) for coords in DISTRICTS.values()
        )

        longitude = ",".join(
            str(coords[1]) for coords in DISTRICTS.values()
        )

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
                timeout=20
            )

            if response.status_code == 429:

                retry_after = response.headers.get("Retry-After")

                try:
                    cooldown = max(
                        ERROR_COOLDOWN,
                        int(retry_after)
                    ) if retry_after else ERROR_COOLDOWN

                except ValueError:
                    cooldown = ERROR_COOLDOWN

                api_cooldown_until = time.time() + cooldown

                print("Weather API: 429 Rate Limit")

                if cached:
                    return cached["data"]

                return {
                    "error": "Weather API rate limit reached. Please try again later."
                }

            response.raise_for_status()

            api_data = response.json()

            if not isinstance(api_data, list):
                raise ValueError("Unexpected weather API response")

            if len(api_data) != len(DISTRICTS):
                raise ValueError("Incomplete district weather response")

            # Save all five districts in cache
            for district_name, data in zip(
                DISTRICTS.keys(), api_data
            ):

                result = {
                    "district": district_name,
                    "temperature": data["current"]["temperature_2m"],
                    "humidity": data["current"]["relative_humidity_2m"],
                    "rainfall": data["current"]["precipitation"],
                    "forecast": data["daily"]
                }

                weather_cache[district_name] = {
                    "time": time.time(),
                    "data": result
                }

            api_cooldown_until = 0

            print("Weather Updated Successfully: All Districts")

            return weather_cache[district]["data"]

        except (
            requests.RequestException,
            KeyError,
            ValueError,
            TypeError
        ) as error:

            print("Weather API Error:", repr(error))

            api_cooldown_until = time.time() + ERROR_COOLDOWN

            # Return old data if available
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
