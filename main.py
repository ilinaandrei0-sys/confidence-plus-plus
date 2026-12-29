
import os
import logging
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

MIN_ODD = 1.70
TARGET_TOTAL_ODD = 5.0
MAX_SELECTIONS = 10

SPORTS = [
    "football",
    "tennis",
    "basketball",
    "table_tennis",
    "handball",
    "baseball",
    "esports"
]


def calculate_implied_probability(odds):
    if odds <= 1:
        return 0.0
    return 1 / odds


def evaluate_selection(selection):
    odds = float(selection["odds"])
    probability = float(selection["probability"])

    if odds < MIN_ODD:
        return False

    if not 0 < probability < 1:
        return False

    expected_value = probability * odds - 1

    return expected_value > 0


def calculate_ticket(selections):
    if not 2 <= len(selections) <= MAX_SELECTIONS:
        return None

    total_odds = 1.0
    probability = 1.0

    for selection in selections:
        if not evaluate_selection(selection):
            return None

        total_odds *= float(selection["odds"])
        probability *= float(selection["probability"])

    return {
        "total_odds": round(total_odds, 2),
        "estimated_probability": round(probability * 100, 2),
        "selections": selections
    }


def main():
    logging.info("CONFIDENCE ++ started")
    logging.info("Sports monitored: %s", SPORTS)
    logging.info("Minimum individual odds: %.2f", MIN_ODD)
    logging.info("Target total odds: %.2f+", TARGET_TOTAL_ODD)
    logging.info("UTC time: %s", datetime.now(timezone.utc))

    logging.info("Waiting for verified sports data sources.")


if __name__ == "__main__":
    main()
