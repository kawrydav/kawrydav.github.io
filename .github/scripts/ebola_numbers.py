"""Updates the number of Ebola cases on the Ebola page (_data/ebola.json) from Wikipedia's table by country.

Only plausible numbers are taken over. Otherwise the page keeps its last numbers with their own date, and the job fails, so that GitHub sends an email.
"""
import json
import re
import sys
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

FILE = Path(__file__).resolve().parents[2] / "_data" / "ebola.json"
API = ("https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=content&rvslots=main&titles=2026_Ebola_epidemic"
       "&redirects=1&format=json&formatversion=2")


def read(text: str) -> dict:
    """The row for the Democratic Republic of the Congo: date, confirmed cases and deaths."""
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->", "", text, flags=re.S)
    table = re.search(r"\|\+\s*Statistics by country as of (\d{1,2} \w+ \d{4})(.*?)\n\|\}", text, re.S)
    if not table:
        raise ValueError("the table by country was not found")
    row = re.search(r"\{\{\s*COD\s*\}\}(.*?)(?:\n\|-|$)", table[2], re.S)
    if not row:
        raise ValueError("the row for Congo was not found")
    cells = [c.strip() for c in re.split(r"\n\s*\||\|\|", row[1]) if c.strip()]   # suspected, cases, deaths, fatality rate, recovered
    cases, deaths = (int(c.replace(",", "")) for c in cells[1:3])
    return {"date": datetime.strptime(table[1], "%d %B %Y").date(), "cases": cases, "deaths": deaths, "rate": float(cells[3].rstrip("% "))}


def problem(new: dict, old: dict, today: date) -> str | None:
    days = (new["date"] - date.fromisoformat(old["updated"])).days
    if new["date"] > today:
        return f"its date, {new['date']}, is in the future"
    if not old["rounded"] - 100 <= new["cases"] <= (old["rounded"] + 100) * 1.02 ** (days + 1):
        return f"{new['cases']} cases do not fit the {old['rounded']} saved {days} days earlier"
    if abs(100 * new["deaths"] / new["cases"] - new["rate"]) > 1.5 or abs(new["rate"] - old["fatality_rate"]) > 5:
        return f"the fatality rate of {new['rate']}% does not fit"
    return None


def main() -> int:
    with urllib.request.urlopen(urllib.request.Request(API, headers={"User-Agent": "ebola-page-updater/1.0"}), timeout=60) as r:
        page = json.load(r)["query"]["pages"][0]
    new, old = read(page["revisions"][0]["slots"]["main"]["content"]), json.loads(FILE.read_text(encoding="utf-8"))
    if str(new["date"]) <= old["updated"]:
        print("Nothing newer than what the page shows")
        return 0
    trouble = problem(new, old, datetime.now(timezone.utc).date())
    if trouble:
        print(f"Not taken over: {trouble}")
        return 1
    rounded = round(new["cases"], -2)
    FILE.write_text(json.dumps({"date": f"{new['date']:%B} {new['date'].day}, {new['date'].year}", "cases": f"{rounded:,}", "fatality_rate": round(new["rate"]),
                                "rounded": rounded, "updated": str(new["date"])}, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(FILE.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
