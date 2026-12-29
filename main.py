
import os
import sys
import logging
import smtplib
import requests

from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from zoneinfo import ZoneInfo

API_URL = "https://v3.football.api-sports.io/fixtures"
TZ = ZoneInfo("Europe/Bucharest")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)


def get_matches():
    key = os.getenv("API_FOOTBALL_KEY")

    if not key:
        raise RuntimeError("API_FOOTBALL_KEY missing")

    now = datetime.now(TZ)

    response = requests.get(
        API_URL,
        headers={"x-apisports-key": key},
        params={
            "date": now.strftime("%Y-%m-%d"),
            "timezone": "Europe/Bucharest"
        },
        timeout=30
    )

    response.raise_for_status()
    data = response.json()

    if data.get("errors"):
        raise RuntimeError(str(data["errors"]))

    return data.get("response", []), now


def build_report(matches, report_type, now):
    if report_type == "QUICK_PICKS":
        title = "QUICK PICKS"
        selected = []

        for match in matches:
            fixture = match["fixture"]
            status = fixture["status"]["short"]

            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(TZ)

            minutes = (kickoff - now).total_seconds() / 60

            if status == "NS" and 0 <= minutes <= 30:
                selected.append(match)

            elif status in {"1H", "HT", "2H", "ET"}:
                selected.append(match)

    elif report_type == "EVENING_PREMIUM":
        title = "EVENING PREMIUM"
        selected = []

        for match in matches:
            fixture = match["fixture"]
            kickoff = datetime.fromisoformat(
                fixture["date"].replace("Z", "+00:00")
            ).astimezone(TZ)

            if fixture["status"]["short"] == "NS":
                if kickoff.hour >= 18:
                    selected.append(match)

    else:
        raise ValueError("Invalid report type")

    lines = [
        f"{title}",
        f"Generated: {now.strftime('%d.%m.%Y %H:%M')}",
        "",
        f"Matches found: {len(selected)}",
        "",
        "IMPORTANT: These are fixtures, not betting predictions."
    ]

    for match in selected:
        fixture = match["fixture"]
        teams = match["teams"]
        league = match["league"]

        home = teams["home"]["name"]
        away = teams["away"]["name"]

        kickoff = datetime.fromisoformat(
            fixture["date"].replace("Z", "+00:00")
        ).astimezone(TZ)

        lines.append(
            f"{home} - {away} | "
            f"{league['name']} | "
            f"{kickoff.strftime('%H:%M')} | "
            f"Status: {fixture['status']['short']}"
        )

    if not selected:
        lines.append("No matching fixtures found.")

    return title, "\n".join(lines)


def send_email(subject, body):
    address = os.getenv("GMAIL_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")

    if not address or not password:
        raise RuntimeError("Gmail secrets missing")

    message = MIMEMultipart()
    message["From"] = address
    message["To"] = address
    message["Subject"] = subject

    message.attach(MIMEText(body, "plain", "utf-8"))

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls()
        server.login(address, password)
        server.send_message(message)

    logging.info("Email sent successfully")


def main():
    report_type = os.getenv("REPORT_TYPE")

    if report_type not in {
        "QUICK_PICKS",
        "EVENING_PREMIUM"
    }:
        raise RuntimeError("Invalid REPORT_TYPE")

    matches, now = get_matches()

    subject, body = build_report(
        matches,
        report_type,
        now
    )

    send_email(subject, body)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("Bot failed")
        sys.exit(1)
