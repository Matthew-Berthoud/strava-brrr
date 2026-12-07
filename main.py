import argparse
import csv
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import date, datetime, timezone
from urllib.parse import parse_qs, urlparse
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from stravalib import exc, unit_helper
from stravalib.client import Client

TOKENS_FILE = "tokens.json"
TIMEZONE = ZoneInfo("US/Eastern")
EXPORT_DATE_FORMAT = "%b %d, %Y, %I:%M:%S %p"
CSV_FILE = "export.csv"
BRRR_CSV_HEADERS = [
    "Activity Date",
    "Elevation Gain",
    "Activity Time",
    "Activity Type",
    "Comment",
    "Distance in Miles",
]
INCOMPATIBLE = [
    "Crossfit",
    "Elliptical",
    "Golf",
    "Hike",
    "IceSkate",
    "InlineSkate",
    "Kayaking",
    "Kitesurf",
    "RockClimbing",
    "Sail",
    "Skateboard",
    "Snowshoe",
    "Surfing",
    "WeightTraining",
    "Windsurf",
    "Workout",
    "Yoga",
]
BRRR_TO_STRAVA = {
    "Run": [
        "Run",
        "Soccer",
        "VirtualRun",
    ],
    "Walk": [
        "StairStepper",
        "Walk",
    ],
    "Ride": [
        "EBikeRide",
        "Handcycle",
        "Ride",
        "Velomobile",
        "VirtualRide",
        "Wheelchair",
    ],
    "Swim": [
        "Swim",
    ],
    "Ski": [
        "AlpineSki",
        "BackcountrySki",
        "NordicSki",
        "RollerSki",
        "Snowboard",
    ],
    "Paddle/Row": [
        "Canoeing",
        "Rowing",
        "StandUpPaddling",
    ],
}


def format_time(total_seconds):
    """Formats a timedelta object into hh:mm:ss or mm:ss."""
    total_seconds = int(total_seconds)
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    if hours > 0:
        return f"{hours:02}:{minutes:02}:{seconds:02}"
    return f"{minutes:02}:{seconds:02}"


def auth():
    if os.path.isfile(TOKENS_FILE):
        print("✅ Tokens file exists. Continuing to script...")
        return

    load_dotenv()
    cid, secret = os.getenv("STRAVA_CLIENT_ID"), os.getenv("STRAVA_CLIENT_SECRET")

    if not cid or not secret:
        raise ValueError("Missing Strava credentials in environment variables.")

    cid = int(cid)

    client = Client()
    auth_url = client.authorization_url(
        client_id=cid, redirect_uri="http://127.0.0.1:5000/authorization"
    )

    print(f"1️⃣  Visit this UL:\n{auth_url}")
    print("  Don't worry about the 404, just copy the URL it tries to redirect you to")

    while True:
        try:
            redirect_url = input("2️⃣ Paste the redirect URL: ").strip()
            code = parse_qs(urlparse(redirect_url).query)["code"][0]

            tokens = client.exchange_code_for_token(
                client_id=cid, client_secret=secret, code=code
            )

            with open(TOKENS_FILE, "w") as f:
                json.dump(tokens, f, indent=4)
            break
        except (KeyError, IndexError):
            print("❌ Invalid URL. Could not find 'code' parameter. Try again.")
        except Exception as e:
            print(f"❌ An error occurred: {e}. Try again.")

    print("✅ Successfully saved tokens. Continuing to script...")


@dataclass
class Activity:
    start_date_local: date
    sport_type: str
    moving_seconds: float
    distance_m: float
    elevation_m: float


def prompt_start_date() -> datetime:
    start_day = "0"
    while not start_day.isnumeric() or int(start_day) < 1 or int(start_day) > 31:
        start_day = input(
            "1️⃣ What day of January would you like to start from? (number 1-31) "
        )
    return datetime(date.today().year, 1, int(start_day), tzinfo=TIMEZONE)


def load_from_api(after: datetime) -> list[Activity]:
    load_dotenv()
    with open(TOKENS_FILE, "r") as f:
        tokens = json.load(f)

    client = Client(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_expires=tokens["expires_at"],
    )

    try:
        raw = list(client.get_activities(after=after, limit=1000))
    except exc.Fault as e:
        if "Inactive" not in str(e):
            raise
        print(
            "❌ Strava says your API application is inactive.\n"
            "   Strava now requires the app owner to have a Strava subscription to use the API.\n"
            "   Either subscribe and re-run, or use your free Strava data export instead:\n"
            "     uv run main.py --export path/to/activities.csv\n"
            "   (see the README for how to get activities.csv)"
        )
        sys.exit(1)

    return [
        Activity(
            start_date_local=a.start_date_local.date(),
            sport_type=a.sport_type.root if a.sport_type else "",
            moving_seconds=float(a.moving_time or 0),
            distance_m=float(a.distance or 0),
            elevation_m=float(a.total_elevation_gain or 0),
        )
        for a in raw
        if a.start_date_local is not None
    ]


def _to_float(value: str) -> float:
    value = value.strip().replace(",", "")
    return float(value) if value else 0.0


def load_from_export(path: str, after: datetime) -> list[Activity]:
    """Read activities.csv from Strava's "Download your data" archive."""
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)

        def col(name: str, last: bool = False) -> int:
            # The export repeats some headers (e.g. Distance): the first copy is in
            # display units, the last copy is raw meters/seconds.
            idxs = [i for i, h in enumerate(header) if h.strip() == name]
            if not idxs:
                raise ValueError(f"Column '{name}' not found in {path}")
            return idxs[-1] if last else idxs[0]

        date_i = col("Activity Date")
        type_i = col("Activity Type")
        moving_i = col("Moving Time", last=True)
        dist_i = col("Distance", last=True)
        elev_i = col("Elevation Gain", last=True)

        activities = []
        for row in reader:
            if not row:
                continue
            started = (
                datetime.strptime(row[date_i], EXPORT_DATE_FORMAT)
                .replace(tzinfo=timezone.utc)
                .astimezone(TIMEZONE)
            )
            if started < after:
                continue
            activities.append(
                Activity(
                    start_date_local=started.date(),
                    # "Virtual Ride" / "E-Bike Ride" -> "VirtualRide" / "EBikeRide"
                    sport_type=re.sub(r"[^A-Za-z0-9]", "", row[type_i]),
                    moving_seconds=_to_float(row[moving_i]),
                    distance_m=_to_float(row[dist_i]),
                    elevation_m=_to_float(row[elev_i]),
                )
            )
    return activities


def coerce_activity_type(activity_type) -> str | None:
    # skip activities that can't really be included in Backyard Brrr
    if activity_type in INCOMPATIBLE:
        return None

    for brrr_type, strava_types in BRRR_TO_STRAVA.items():
        if activity_type in strava_types:
            return brrr_type
    return None


def save_data(activities: list[Activity]):
    rows = []

    for a in activities:
        activity_type = coerce_activity_type(a.sport_type)
        if activity_type is None:
            continue

        # unit_helper.miles() on a bare float just labels it as miles, so tag as meters first
        miles = unit_helper.meters(a.distance_m).to("mi").magnitude
        brrr_activity = {
            "Activity Date": a.start_date_local.strftime("%Y-%m-%d"),
            "Elevation Gain": f"{round(a.elevation_m, 1)} meters",
            "Activity Time": format_time(a.moving_seconds),
            "Activity Type": activity_type,
            "Comment": "outside",
            "Distance in Miles": f"{round(miles, 2)} miles",
        }
        rows.append(brrr_activity)

    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=BRRR_CSV_HEADERS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"✅ Wrote activities to {CSV_FILE}")


def main():
    parser = argparse.ArgumentParser(
        description="Export Strava activities to a Backyard Brrr CSV."
    )
    parser.add_argument(
        "--export",
        metavar="ACTIVITIES_CSV",
        help="path to activities.csv from Strava's data export (skips the Strava API)",
    )
    args = parser.parse_args()

    if args.export:
        data = load_from_export(args.export, prompt_start_date())
    else:
        auth()
        data = load_from_api(prompt_start_date())
    save_data(data)


if __name__ == "__main__":
    main()
