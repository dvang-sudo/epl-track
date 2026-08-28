"""
scrape.py — Fetch EPL fixtures and write schedule.json
Run by GitHub Actions on cron, or manually: python scrape.py
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

OUT = Path(__file__).parent / "schedule.json"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
}

# The PL site's own internal API (returns JSON, CORS-restricted but fine from a server)
PL_API = (
    "https://footballapi.pulselive.com/football/fixtures"
    "?comps=1&compSeasons=719&page=0&pageSize=380&sort=asc&statuses=U,L,C"
)
PL_API_HEADERS = {
    "Origin": "https://www.premierleague.com",
    "Referer": "https://www.premierleague.com/",
    "User-Agent": HEADERS["User-Agent"],
}

FALLBACK_URL = "https://www.premierleague.com/fixtures"


def fetch_via_api() -> dict:
    """Try the Pulse Live JSON API first (most reliable)."""
    print("Trying PL Pulse API...")
    resp = requests.get(PL_API, headers=PL_API_HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()

    schedule = {
        "season": "2025/26",
        "last_updated": datetime.utcnow().isoformat() + "Z",
        "matchweeks": {},
    }

    for item in data.get("content", []):
        gw = str(item.get("gameweek", {}).get("gameweek", 0))
        if gw == "0":
            continue

        if gw not in schedule["matchweeks"]:
            schedule["matchweeks"][gw] = {"matches": []}

        ko = item.get("kickoff", {})
        ko_label = ko.get("label", "")  # "Sat 16 Aug 2025, 15:00"
        ko_millis = ko.get("millis", 0)

        match_date = ""
        match_time = ""
        if ko_millis:
            dt = datetime.utcfromtimestamp(ko_millis / 1000)
            match_date = dt.strftime("%Y-%m-%d")
            match_time = dt.strftime("%H:%M")
        elif ko_label:
            parts = ko_label.rsplit(",", 1)
            match_time = parts[-1].strip() if len(parts) > 1 else ""

        teams = item.get("teams", [])
        home = teams[0].get("team", {}).get("name", "TBD") if len(teams) > 0 else "TBD"
        away = teams[1].get("team", {}).get("name", "TBD") if len(teams) > 1 else "TBD"

        # Shorten common long names
        for src, dst in [("Manchester United", "Man United"), ("Manchester City", "Man City"),
                         ("Wolverhampton Wanderers", "Wolverhampton"),
                         ("Nottingham Forest", "Nott'm Forest"),
                         ("Tottenham Hotspur", "Tottenham"),
                         ("West Ham United", "West Ham"),
                         ("AFC Bournemouth", "Bournemouth"),
                         ("Brighton and Hove Albion", "Brighton"),
                         ("Ipswich Town", "Ipswich"),
                         ("Leicester City", "Leicester"),
                         ("Southampton FC", "Southampton"),
                         ("Crystal Palace", "Crystal Palace")]:
            home = home.replace(src, dst)
            away = away.replace(src, dst)

        mid = f"{home.lower().replace(' ', '-')}-vs-{away.lower().replace(' ', '-')}-{gw}"
        ground = item.get("ground", {}).get("name", "")

        status_raw = item.get("status", "U")
        status = {"U": "scheduled", "L": "live", "C": "completed"}.get(status_raw, "scheduled")

        score = ""
        if status == "completed":
            ht = teams[0].get("score", 0) if len(teams) > 0 else 0
            at = teams[1].get("score", 0) if len(teams) > 1 else 0
            score = f"{ht}–{at}"

        match = {
            "id": mid,
            "home": home,
            "away": away,
            "date": match_date,
            "time": match_time,
            "venue": ground,
            "status": status,
        }
        if score:
            match["score"] = score

        schedule["matchweeks"][gw]["matches"].append(match)

    # Sort matchweeks and add date ranges
    for gw, wd in schedule["matchweeks"].items():
        dates = sorted(set(m["date"] for m in wd["matches"] if m["date"]))
        if dates:
            fmt = lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%b %d")
            wd["date_range"] = f"{fmt(dates[0])}–{fmt(dates[-1])}, {dates[0][:4]}"

    return schedule


def fetch_via_html() -> dict:
    """Fallback: scrape the HTML fixtures page."""
    print("Falling back to HTML scrape...")
    resp = requests.get(FALLBACK_URL, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")

    schedule = {
        "season": "2025/26",
        "last_updated": datetime.utcnow().isoformat() + "Z",
        "matchweeks": {},
    }

    fixture_lists = soup.select(
        "[data-competition-matches-list], .fixtures__matches-list, .matchList"
    )
    current_week = "1"
    for section in fixture_lists:
        week_el = section.select_one(".matchWeek, [data-matchweek]")
        if week_el:
            wn = re.search(r"(\d+)", week_el.get_text())
            if wn:
                current_week = wn.group(1)

        matches = []
        for mel in section.select(".match-fixture, .fixture, [data-comp-match-item]"):
            home_el = mel.select_one(
                ".match-fixture__team--home .match-fixture__short-name, .team--home .teamName"
            )
            away_el = mel.select_one(
                ".match-fixture__team--away .match-fixture__short-name, .team--away .teamName"
            )
            time_el = mel.select_one(".match-fixture__date, time")
            date_el = mel.select_one("[data-kickoff], time[datetime]")

            home = home_el.get_text(strip=True) if home_el else "TBD"
            away = away_el.get_text(strip=True) if away_el else "TBD"
            kick = time_el.get_text(strip=True) if time_el else "TBD"
            md = ""
            if date_el:
                md = date_el.get("datetime", "") or date_el.get("data-kickoff", "")

            mid = f"{home.lower().replace(' ','-')}-vs-{away.lower().replace(' ','-')}-{current_week}"
            matches.append({
                "id": mid, "home": home, "away": away,
                "date": md, "time": kick, "venue": "", "status": "scheduled",
            })

        if matches:
            schedule["matchweeks"][current_week] = {"matches": matches}

    return schedule


def main():
    try:
        schedule = fetch_via_api()
    except Exception as e:
        print(f"API failed ({e}), trying HTML...")
        try:
            schedule = fetch_via_html()
        except Exception as e2:
            print(f"HTML scrape also failed: {e2}")
            sys.exit(1)

    if not schedule.get("matchweeks"):
        print("WARNING: No fixtures found. Keeping existing file.")
        sys.exit(0)

    total = sum(len(w["matches"]) for w in schedule["matchweeks"].values())
    weeks = len(schedule["matchweeks"])
    print(f"Scraped {total} fixtures across {weeks} matchweeks.")

    with open(OUT, "w") as f:
        json.dump(schedule, f, indent=2)
    print(f"Written to {OUT}")


if __name__ == "__main__":
    main()
