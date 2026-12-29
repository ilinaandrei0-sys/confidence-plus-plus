
import os
import sys
import json
import logging
import requests

from datetime import datetime
from zoneinfo import ZoneInfo

# CONFIGURATION
API_URL = "https://v3.football.api-sports.io/fixtures"
TIMEZONE = "Europe/Bucharest"

LIVE_STATUSES = {
    "1H", "HT", "2H", "ET", "BT", "P", "INT", "SUSP"
}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def get_fixtures():
    api_key = os.getenv("API_FOOTBALL_KEY")

    if not api_key:
        raise RuntimeError("API_FOOTBALL_KEY is missing")

    now = datetime.now(ZoneInfo(TIMEZONE))
    today = now.strftime("%Y-%m-%d")

    headers = {
        "x-apisports-key": api_key
    }

    params = {
        "date": today,
        "timezone": TIMEZONE
    }

    response = requests.get(
        API_URL,
        headers=headers,
        params=params,
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if data.get("errors"):
        raise RuntimeError(
            "API error: " + str(data["errors"])
        )

    logging.info(
        "API requests remaining: %s",
        response.headers.get(
            "x-ratelimit-requests-remaining",
            "unknown"
        )
    )

    return data.get("response", []), now


def analyze_fixtures(fixtures, now):
    live_matches = []
    upcoming_matches = []

    for match in fixtures:
        fixture = match.get("fixture", {})
        teams = match.get("teams", {})
        league = match.get("league", {})
        status = fixture.get("status", {}).get("short")

        home = teams.get("home", {}).get("name", "Unknown")
        away = teams.get("away", {}).get("name", "Unknown")

        kickoff = datetime.fromisoformat(
            fixture["date"].replace("Z", "+00:00")
        )

        kickoff = kickoff.astimezone(
            ZoneInfo(TIMEZONE)
        )

        item = {
            "id": fixture.get("id"),
            "home": home,
            "away": away,
            "league": league.get("name"),
            "kickoff": kickoff.isoformat(),
            "status": status
        }

        if status in LIVE_STATUSES:
            live_matches.append(item)

        elif status == "NS":
            minutes = (
                kickoff - now
            ).total_seconds() / 60

            if 0 <= minutes <= 30:
                item["minutes_until_start"] = round(
                    minutes, 1
                )
                upcoming_matches.append(item)

    return live_matches, upcoming_matches


def main():
    logging.info("CONFIDENCE ++ starting")
    logging.info("Football scanner initialized")

    try:
        fixtures, now = get_fixtures()

        live, upcoming = analyze_fixtures(
            fixtures, now
        )

        logging.info("Total fixtures today: %s", len(fixtures))
        logging.info("Live matches: %s", len(live))
        logging.info("Starting within 30 minutes: %s", len(upcoming))

        for match in live:
            logging.info(
                "LIVE | %s vs %s | %s",
                match["home"],
                match["away"],
                match["league"]
            )

        for match in upcoming:
            logging.info(
                "UPCOMING | %s vs %s | starts in %s minutes",
                match["home"],
                match["away"],
                match["minutes_until_start"]
            )

        os.makedirs("data", exist_ok=True)

        with open(
            "data/fixtures_today.json",
            "w",
            encoding="utf-8"
        ) as file:
            json.dump(
                {
                    "updated_at": now.isoformat(),
                    "live": live,
                    "upcoming": upcoming
                },
                file,
                ensure_ascii=False,
                indent=2
            )

        logging.info("Fixture scan completed successfully")

    except Exception as error:
        logging.error("Scanner failed: %s", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
