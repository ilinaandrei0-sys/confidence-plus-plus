
import os
import sys
import requests
import smtplib
import unicodedata
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from email.message import EmailMessage

BUCHAREST = ZoneInfo("Europe/Bucharest")
SPORTDB_URL = "https://sportdb.io/v1"
SPORTAPI_URL = "https://sportapi.ai/api"
TIMEOUT = 25
MIN_ODDS = 1.70
MAX_MATCHES = 3


def get_json(url, headers, params=None):
    response = requests.get(
        url, headers=headers, params=params, timeout=TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def normalize_name(value):
    value = str(value or "").lower().strip()
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(value.split())


def parse_datetime(value):
    if not value:
        return None

    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(BUCHAREST)
    except (ValueError, TypeError):
        return None


def get_sportapi_fixtures(now):
    key = os.getenv("SPORTAPI_KEY")
    if not key:
        return [], "SPORTAPI: secret lipsă"

    try:
        date_value = now.strftime("%Y-%m-%d")
        data = get_json(
            f"{SPORTAPI_URL}/fixtures/date/{date_value}",
            {"X-Api-Key": key}
        )

        if not data.get("success"):
            return [], "SPORTAPI: răspuns fără succes"

        fixtures = data.get("data", [])
        return fixtures, f"SPORTAPI: OK — {len(fixtures)} meciuri"
    except Exception as exc:
        return [], f"SPORTAPI: EROARE — {type(exc).__name__}: {exc}"


def get_sportdb_odds():
    key = os.getenv("SPORTDB_KEY")
    if not key:
        return [], "SPORTDB: secret lipsă"

    try:
        data = get_json(
            f"{SPORTDB_URL}/football/odds",
            {"X-API-Key": key},
            {"hours": 72, "limit": 3, "timezone": "Europe/Bucharest"}
        )

        errors = data.get("errors", [])
        if errors:
            return [], f"SPORTDB: API a returnat erori: {errors}"

        events = data.get("response", [])
        if isinstance(events, dict):
            events = [events]

        return events, f"SPORTDB: OK — {len(events)} evenimente cu cote"
    except Exception as exc:
        return [], f"SPORTDB: EROARE — {type(exc).__name__}: {exc}"


def market_probabilities(best):
    outcomes = {}

    for name in ("home", "draw", "away"):
        item = best.get(name) or {}
        odd = item.get("odd")

        try:
            odd = float(odd)
        except (TypeError, ValueError):
            continue

        if odd <= 1:
            continue

        outcomes[name] = {
            "odd": odd,
            "book": item.get("book", "nespecificat"),
            "raw_probability": 1 / odd
        }

    total = sum(x["raw_probability"] for x in outcomes.values())

    if total > 0:
        for item in outcomes.values():
            item["market_probability"] = (
                item["raw_probability"] / total
            )

    return outcomes


def get_report_matches(events, report_type, now):
    selected = []

    for event in events:
        kickoff = parse_datetime(event.get("kickoff"))
        if not kickoff or kickoff <= now:
            continue

        minutes = (kickoff - now).total_seconds() / 60

        if report_type == "QUICK_PICKS":
            if not (5 <= minutes <= 60):
                continue

        elif report_type == "EVENING_PREMIUM":
            if not (kickoff.hour >= 17 and kickoff.date() == now.date()):
                continue

        else:
            continue

        selected.append((kickoff, event))

    selected.sort(key=lambda x: x[0])
    return selected[:MAX_MATCHES]


def build_report(report_type, sportapi_fixtures, sportapi_status,
                 odds_events, sportdb_status, now):

    lines = [
        "CONFIDENCE PLUS PLUS",
        f"Raport: {report_type}",
        f"Generat: {now.strftime('%d.%m.%Y %H:%M')} — ora României",
        "",
        "STATUS CONEXIUNI",
        sportapi_status,
        sportdb_status,
        "",
        "ANALIZA COTELOR 1X2",
        "Probabilitățile sunt implicite din cotele pieței, "
        "normalizate pentru marjă. Nu sunt predicții independente.",
        ""
    ]

    matches = get_report_matches(odds_events, report_type, now)

    if not matches:
        lines.extend([
            "Nu au fost găsite evenimente cu cote disponibile "
            "în intervalul acestui raport.",
            "",
            "Nu au fost inventate selecții."
        ])
        return "\n".join(lines)

    sportapi_lookup = {}

    for fixture in sportapi_fixtures:
        home = normalize_name(fixture.get("home_team"))
        away = normalize_name(fixture.get("away_team"))
        if home and away:
            sportapi_lookup[(home, away)] = fixture

    for index, (kickoff, event) in enumerate(matches, start=1):
        home = event.get("home", "Echipa gazdă")
        away = event.get("away", "Echipa oaspete")
        league = event.get("league", "Competiție necunoscută")
        best = event.get("best") or {}
        probabilities = market_probabilities(best)

        lines.extend([
            f"MECI {index}: {home} — {away}",
            f"Competiție: {league}",
            f"Start: {kickoff.strftime('%d.%m.%Y %H:%M')}",
            f"Actualitatea cotei: {event.get('age_seconds', 'necunoscut')} secunde",
        ])

        fixture = sportapi_lookup.get((
            normalize_name(home), normalize_name(away)
        ))

        if fixture:
            lines.append(
                "SportAPI: meci identificat; "
                f"status {fixture.get('status', 'necunoscut')}."
            )
        else:
            lines.append(
                "SportAPI: nu am identificat o potrivire exactă "
                "pentru acest meci."
            )

        lines.append("")

        eligible = []

        for outcome, label in (
            ("home", "Victorie gazde"),
            ("draw", "Egal"),
            ("away", "Victorie oaspeți")
        ):
            item = probabilities.get(outcome)
            if not item:
                continue

            odd = item["odd"]
            probability = item.get("market_probability", 0) * 100

            lines.append(
                f"{label}: cotă {odd:.2f} | "
                f"probabilitate implicită ajustată {probability:.1f}% | "
                f"sursă: {item['book']}"
            )

            if odd >= MIN_ODDS:
                eligible.append((label, odd, probability))

        if eligible:
            lines.append(
                "Piețe care trec filtrul de cotă 1.70: "
                + "; ".join(
                    f"{label} ({odd:.2f})"
                    for label, odd, _ in eligible
                )
            )
            lines.append(
                "Statistici independente suficiente: "
                "neconfirmate în această versiune. "
                "Nu este o recomandare validată."
            )
        else:
            lines.append(
                "Nicio cotă nu îndeplinește pragul minim de 1.70."
            )

        lines.append("-" * 45)

    lines.extend([
        "",
        "IMPORTANT",
        "Acest raport este o analiză preliminară a pieței 1X2.",
        "Nu garantează câștiguri și nu reprezintă un model "
        "statistic validat.",
        "Nu sunt create bilete combinate în această versiune."
    ])

    return "\n".join(lines)


def send_email(subject, body):
    address = os.getenv("GMAIL_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")

    if not address or not password:
        raise RuntimeError("Lipsește configurarea Gmail.")

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = address
    message["To"] = address
    message.set_content(body)

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(address, password)
        server.send_message(message)

    print("GMAIL: SUCCESS — raport trimis.")


def main():
    report_type = os.getenv("REPORT_TYPE", "QUICK_PICKS").upper()

    if report_type not in ("QUICK_PICKS", "EVENING_PREMIUM"):
        print("REPORT_TYPE invalid.")
        sys.exit(1)

    now = datetime.now(BUCHAREST)
    print(f"Raport selectat: {report_type}")
    print(f"Ora României: {now.isoformat()}")

    fixtures, sportapi_status = get_sportapi_fixtures(now)
    odds_events, sportdb_status = get_sportdb_odds()

    print(sportapi_status)
    print(sportdb_status)

    report = build_report(
        report_type,
        fixtures,
        sportapi_status,
        odds_events,
        sportdb_status,
        now
    )

    print("\n" + report)

    subject = (
        "CONFIDENCE PLUS PLUS — "
        + ("QUICK PICKS" if report_type == "QUICK_PICKS"
           else "EVENING PREMIUM")
    )

    send_email(subject, report)


if __name__ == "__main__":
    main()
