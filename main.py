import re
import sys
from datetime import datetime, date

import requests

BERLIN_DE_API_URL = "https://datenregister.berlin.de/api/3/action/package_show?id=simple_search_wwwberlindesenwebservicemaerktefestewochentroedelmaerkte"
BERLIN_DE_WEBSITE_URL = "https://daten.berlin.de/datensaetze/simple_search_wwwberlindesenwebservicemaerktefestewochentroedelmaerkte"
WO_IST_MARKT_DE_WEBSITE_URL = "https://wo-ist-markt.de/cities/berlin.json"


def check_url(url: str, alias: str, *, read_json=False):
    if not url:
        print(f"⚠️ {alias}: missing URL.")
        return None
    try:
        response = requests.get(url, allow_redirects=False, timeout=30)
        if response.status_code != 200:
            location = response.headers.get("Location")
            destination = f" -> {location}" if location else ""
            print(f"⚠️ {alias}: HTTP {response.status_code} at {url}{destination}")
            return None
        result = response.json() if read_json else True
        if read_json and not isinstance(result, dict):
            raise ValueError("Expected a JSON object")
    except (requests.RequestException, ValueError) as error:
        print(f"⚠️ {alias}: {error}")
        return None
    print(f"👍 {alias} returns HTTP 200.")
    return result


def get_geojson_url(data: dict) -> str:
    for resource in data['result']['resources']:
        if resource['format'] == "GeoJSON":
            return resource['url']
    return ""


def get_berlin_de_updated_at(data: dict) -> date:
    updated_at = data['result']['date_updated']
    return parse_date(updated_at, '%Y-%m-%d')


def get_wo_ist_markt_de_updated_at(data: dict) -> date:
    title = data['metadata']['data_source']['title']
    return get_date(title)


def get_date(title: str) -> date:
    date_str = re.search(r'\d{2}\.\d{2}\.\d{4}', title).group()
    return parse_date(date_str, '%d.%m.%Y')


def parse_date(date_str: str, format_str: str) -> date:
    return datetime.strptime(date_str, format_str).date()


def main() -> int:
    website = check_url(BERLIN_DE_WEBSITE_URL, "daten.berlin.de")
    source = check_url(BERLIN_DE_API_URL, "datenregister.berlin.de", read_json=True)
    target = check_url(WO_IST_MARKT_DE_WEBSITE_URL, "wo-ist-markt.de", read_json=True)

    if source is None:
        return 1
    try:
        geojson_url = get_geojson_url(source)
    except (KeyError, TypeError):
        geojson_url = ""
    geojson = check_url(geojson_url, "GeoJSON URL")
    if target is None:
        return 1

    try:
        source_date = get_berlin_de_updated_at(source)
        target_date = get_wo_ist_markt_de_updated_at(target)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        print(f"⚠️ Cannot compare update dates: {error}")
        return 1

    if source_date != target_date:
        print("⚠️ Error: The dates do not match.")
        print(f"{source_date} (berlin.de)")
        print(f"{target_date} (wo-ist-markt.de)")
        return 1

    print("✅ The dates do match.")
    return 0 if website and geojson else 1


if __name__ == "__main__":
    sys.exit(main())
