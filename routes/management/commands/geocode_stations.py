import csv
import io
from pathlib import Path

import requests
from django.core.management.base import BaseCommand, CommandError

DATA_DIR = Path(__file__).resolve().parents[3] / "data"
SOURCE = DATA_DIR / "fuel-prices-for-be-assessment.csv"
OUTPUT = DATA_DIR / "stations_geocoded.csv"
CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/locations/addressbatch"
US_STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".split())

class Command(BaseCommand):
    help = "Batch-geocode supplied US fuel stops once with the free US Census Geocoder."

    def add_arguments(self, parser):
        parser.add_argument("--source", default=str(SOURCE))
        parser.add_argument("--output", default=str(OUTPUT))
        parser.add_argument("--benchmark", default="Public_AR_Current")

    def handle(self, *args, **options):
        source, output = Path(options["source"]), Path(options["output"])
        if not source.exists():
            raise CommandError(f"Fuel-price CSV not found: {source}")
        unique, source_rows = {}, 0
        with source.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                state = row["State"].strip().upper()
                if state not in US_STATES:
                    continue
                source_rows += 1
                key = (row["OPIS Truckstop ID"], row["Truckstop Name"], row["Address"], row["City"], state)
                unique.setdefault(key, row)
        if not unique:
            raise CommandError("No eligible US stops found in the supplied CSV.")
        if len(unique) > 10000:
            raise CommandError("The Census batch endpoint accepts at most 10,000 records.")
        matched = {}
        entries = list(unique.values())
        batch_size = 1000
        for offset in range(0, len(entries), batch_size):
            batch = io.StringIO(newline="")
            writer = csv.writer(batch)
            chunk = entries[offset:offset + batch_size]
            for index, row in enumerate(chunk, offset + 1):
                writer.writerow([index, row["Address"], row["City"], row["State"], ""])
            try:
                response = requests.post(CENSUS_URL, data={"benchmark": options["benchmark"]},
                                         files={"addressFile": ("fuel_stops.csv", batch.getvalue(), "text/csv")}, timeout=180)
                response.raise_for_status()
            except requests.RequestException as exc:
                raise CommandError(f"Census batch {offset // batch_size + 1} failed: {exc}") from exc
            for line in response.text.splitlines():
                try:
                    result = next(csv.reader([line]))
                    if len(result) >= 6 and result[2] == "Match":
                        lon, lat = result[5].split(",")
                        matched[int(result[0])] = (lat.strip(), lon.strip())
                except (ValueError, IndexError, csv.Error):
                    continue
            self.stdout.write(f"Processed {min(offset + len(chunk), len(entries))} of {len(entries)} addresses; {len(matched)} matched.")
        output.parent.mkdir(parents=True, exist_ok=True)
        fields = ["OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price", "Latitude", "Longitude"]
        with output.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            for index, row in enumerate(unique.values(), 1):
                if index not in matched:
                    continue
                lat, lon = matched[index]
                writer.writerow({**{key: row[key] for key in fields if key in row}, "Latitude": lat, "Longitude": lon})
        self.stdout.write(self.style.SUCCESS(f"Geocoded {len(matched)} of {len(unique)} unique US stops (from {source_rows} US CSV rows). Saved {output}."))
        if not matched:
            raise CommandError("No rows matched. Check the source address quality and Census response.")

