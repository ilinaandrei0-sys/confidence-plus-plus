
import os
import sys
import requests
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage

TIMEOUT = 25


def test_sportapi():
    key = os.getenv("SPORTAPI_KEY")
    if not key:
        return "SPORTAPI: FAILED — secret SPORTAPI_KEY lipsește."

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    url = f"https://sportapi.ai/api/fixtures/date/{today}"

    try:
        response = requests.get(
            url,
            headers={"X-Api-Key": key},
            timeout=TIMEOUT
        )

        if response.status_code != 200:
            return f"SPORTAPI: FAILED — HTTP {response.status_code}"

        data = response.json()
        matches = data.get("data", [])

        return (
            "SPORTAPI: SUCCESS\n"
            f"HTTP: {response.status_code}\n"
            f"Meciuri găsite: {len(matches)}"
        )
    except Exception as exc:
        return f"SPORTAPI: FAILED — {type(exc).__name__}: {exc}"


def test_sportdb():
    key = os.getenv("SPORTDB_KEY")
    if not key:
        return "SPORTDB: FAILED — secret SPORTDB_KEY lipsește."

    headers = {"X-API-Key": key}
    base_url = "https://sportdb.io/v1"
    results = []

    # 1. Verifică cheia și contul
    try:
        response = requests.get(
            f"{base_url}/me",
            headers=headers,
            timeout=TIMEOUT
        )
        response.raise_for_status()
        account = response.json().get("response", {})
        results.append(
            "Cont: SUCCESS\n"
            f"Plan: {account.get('plan', 'necunoscut')}\n"
            f"Cereri rămase azi: {account.get('remaining_today', 'necunoscut')}"
        )
    except Exception as exc:
        return f"SPORTDB: FAILED la verificarea contului — {type(exc).__name__}: {exc}"

    # 2. Verifică sporturile disponibile
    try:
        response = requests.get(
            f"{base_url}/sports",
            headers=headers,
            timeout=TIMEOUT
        )
        response.raise_for_status()
        data = response.json()
        sports = data.get("response", data.get("data", []))
        names = [
            item.get("title", item.get("key", "necunoscut"))
            for item in sports
        ]
        results.append("Sporturi: " + (", ".join(names) if names else "listă goală"))
    except Exception as exc:
        results.append(f"Sporturi: FAILED — {type(exc).__name__}: {exc}")

    # 3. Verifică eșantionul gratuit de cote
    try:
        response = requests.get(
            f"{base_url}/football/odds",
            headers=headers,
            params={"limit": 3},
            timeout=TIMEOUT
        )
        response.raise_for_status()
        data = response.json()
        odds = data.get("response", [])
        results.append(
            f"Cote fotbal: SUCCESS\n"
            f"Evenimente primite: {len(odds)}"
        )
    except Exception as exc:
        results.append(f"Cote fotbal: FAILED — {type(exc).__name__}: {exc}")

    return "SPORTDB: SUCCESS — cheia și contul au fost acceptate\n" + "\n".join(results)


def send_test_email(report):
    address = os.getenv("GMAIL_ADDRESS")
    password = os.getenv("GMAIL_APP_PASSWORD")

    if not address or not password:
        raise RuntimeError("Lipsește GMAIL_ADDRESS sau GMAIL_APP_PASSWORD.")

    message = EmailMessage()
    message["Subject"] = "CONFIDENCE PLUS PLUS — Test conexiuni"
    message["From"] = address
    message["To"] = address
    message.set_content(
        "Salut!\n\n"
        "Acesta este emailul de test pentru CONFIDENCE PLUS PLUS.\n\n"
        f"{report}\n\n"
        "Acesta este doar un test tehnic. Nu conține recomandări de pariuri."
    )

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(address, password)
        server.send_message(message)

    print("GMAIL: SUCCESS — emailul de test a fost trimis.")


def main():
    print("Încep testele CONFIDENCE PLUS PLUS...\n")

    sportapi_result = test_sportapi()
    print(sportapi_result)

    sportdb_result = test_sportdb()
    print("\n" + sportdb_result)

    report = (
        "REZULTATE TEST\n"
        "==============\n\n"
        f"{sportapi_result}\n\n"
        f"{sportdb_result}"
    )

    try:
        send_test_email(report)
    except Exception as exc:
        print(f"GMAIL: FAILED — {type(exc).__name__}: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
