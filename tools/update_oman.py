"""Read the ministry's default Muscat monthly table. Run from repository root."""
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from datetime import date
from pathlib import Path
import json
import re

URL = "https://www.mara.gov.om/arabic/calendar_page2.asp"

class Rows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            if self.row is not None:
                self.row.append(" ".join(self.cell).strip())
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row = None

def main():
    req = Request(URL, headers={"User-Agent": "Mozilla/5.0 ShaluqPrayerCalendar/1.0"})
    with urlopen(req, timeout=45) as response:
        page = response.read().decode("utf-8", errors="replace")
    parser = Rows()
    parser.feed(page)
    months = {}
    for row in parser.rows:
        if len(row) != 7:
            continue
        match = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", row[0])
        if not match or not all(re.fullmatch(r"\d{1,2}:\d{2}", x) for x in row[1:]):
            continue
        day, month, year = map(int, match.groups())
        try:
            key = date(year, month, day).isoformat()
            hours = [tuple(map(int, x.split(":"))) for x in row[1:]]
            if any(h > 23 or m > 59 for h, m in hours):
                continue
            # Ministry displays afternoon/evening hours without AM/PM.
            for i in (3, 4, 5):
                h, m = hours[i]
                if h < 12:
                    hours[i] = (h + 12, m)
            minutes = [h * 60 + m for h, m in hours]
            if not all(a < b for a, b in zip(minutes, minutes[1:])):
                continue
        except ValueError:
            continue
        values = [f"{h:02}:{m:02}" for h, m in hours]
        times = dict(zip(("Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"), values))
        months.setdefault(key[:7], {})[key] = times
    if not months or any(len(days) < 28 for days in months.values()):
        raise RuntimeError("Ministry table missing or incomplete; existing data retained")
    for month, days in months.items():
        folder = Path("prayer-data/oman")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{month}.json").write_text(json.dumps({
            "source": "MARA Muscat", "url": URL, "days": days
        }, indent=2), encoding="utf-8")
    print("Updated:", ", ".join(months))

if __name__ == "__main__":
    main()
