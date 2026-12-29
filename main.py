
import os
import requests
from datetime import datetime
from zoneinfo import ZoneInfo

API_KEY = os.getenv("SPORTAPI_KEY")
BASE_URL = "https://sportapi.ai/api"

def main():
    if not API_KEY:
        raise RuntimeError("SPORTAPI_KEY missing")

    today = datetime.now(
        ZoneInfo("Europe/Bucharest")
    ).strftime("%Y-%m-%d")

    url = f"{BASE_URL}/fixtures/date/{today}"

    response = requests.get(
        url,
        headers={"X-Api-Key": API_KEY},
        timeout=30
    )

    print("HTTP STATUS:", response.status_code)

    response.raise_for_status()
    result = response.json()

    if not result.get("success"):
        raise RuntimeError("API returned an unsuccessful response")

    matches = result.get("data", [])

    print("API CONNECTION: SUCCESS")
    print("DATE:", today)
    print("TOTAL MATCHES:", len(matches))

    for match in matches[:15]:
        print(
            match.get("league_name"),
            "|",
            match.get("home_team"),
            "-",
            match.get("away_team"),
            "|",
            match.get("status")
        )

    print(
        "DAILY REQUESTS REMAINING:",
        response.headers.get("X-RateLimit-Remaining", "unknown")
    )

if __name__ == "__main__":
    main()
