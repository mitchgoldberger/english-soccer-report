"""Builds a folder of fake ESPN replies from tests/sample_data.json, so the app can be
run and tested offline:  ESDR_FIXTURES=tests/fixtures streamlit run streamlit_app.py"""
import json, re, sys, zlib
from datetime import datetime, timedelta
from pathlib import Path

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "sample_data.json"
OUT = Path(__file__).parent / "fixtures"
CODES = {"pl": "eng.1", "ch": "eng.2", "l1": "eng.3", "l2": "eng.4"}

def tid(name):
    return "360" if name == "Manchester United" else str(1000 + zlib.crc32(name.encode()) % 90000)

def team(name):
    return {"id": tid(name), "displayName": name, "logos": [{"href": ""}]}

def goals(text, home, away):
    out = []
    for side, part in zip((home, away), (text.split(";") + [""])[:2]):
        name = None
        for tok in [t.strip() for t in part.split(",") if t.strip()]:
            m = re.match(r"(?:(.*?)\s+)?(\d+(?:\+\d+)?)'(.*)", tok)
            if not m:
                continue
            name = m.group(1) or name
            out.append({"scoringPlay": True, "clock": {"displayValue": m.group(2) + "'"},
                        "athletesInvolved": [{"displayName": name or "?"}], "team": {"id": tid(side)},
                        "penaltyKick": "pen" in m.group(3), "ownGoal": "og" in m.group(3)})
    return out

def event(when, home, away, hs=None, as_=None, scorers=""):
    post = hs is not None
    return {"date": when, "status": {"type": {"state": "post" if post else "pre",
                                              "shortDetail": "FT" if post else when}},
            "competitions": [{"competitors": [
                {"homeAway": "home", "team": team(home), "score": str(hs if post else 0)},
                {"homeAway": "away", "team": team(away), "score": str(as_ if post else 0)}],
                "details": goals(scorers, home, away) if post else []}]}

def write(name, obj):
    (OUT / f"{name}.json").write_text(json.dumps(obj))

OUT.mkdir(exist_ok=True)
d = json.loads(SRC.read_text())
for lg in d["leagues"]:
    code = CODES[lg["id"]]
    entries = []
    for i, row in enumerate(lg["table"], 1):
        name, p, w, dr, l, gf, ga, pts = row[:8]
        ded = int(re.sub(r"[^0-9]", "", row[8])) if len(row) > 8 else 0
        st = dict(rank=i, gamesPlayed=p, wins=w, ties=dr, losses=l, pointsFor=gf, pointsAgainst=ga,
                  pointDifferential=gf - ga, points=pts, deductions=ded)
        entries.append({"team": team(name), "stats": [{"name": k, "value": v} for k, v in st.items()]})
    write(f"{code}_standings", {"children": [{"standings": {"entries": entries}}]})
    days = {}
    for when, h, hs, as_, a, sc in lg["results"]:
        days.setdefault(when[:10].replace("-", ""), []).append(event(when, h, a, hs, as_, sc))
    for when, h, a in lg["fixtures"]:
        days.setdefault(when[:10].replace("-", ""), []).append(event(when, h, a))
    for day, evs in days.items():
        write(f"{code}_scoreboard_dates-{day}", {"events": evs})
    write(f"{code}_statistics", {"stats": [{"name": "goalsLeaders", "leaders": [
        {"value": n, "athlete": {"displayName": p, "team": {"displayName": t}, "statistics": [
            {"name": "appearances", "value": 14}, {"name": "totalGoals", "value": n},
            {"name": "goalAssists", "value": (len(p) % 5)}]}} for p, t, n in lg["scorers"]]}]})
    arts = [{"headline": text.split(";")[0][:90], "description": text, "published": day + "T09:00:00Z",
             "links": {"web": {"href": "https://www.espn.com/soccer/"}}, "images": []} for day, text in lg["news"]]
    write(f"{code}_news_limit-30", {"articles": arts})
write("eng.1_news_limit-30_team-360", {"articles": [
    {"headline": "Cunha double as United beat Coventry", "description": "Matheus Cunha scored twice in three minutes.",
     "published": "2026-12-05T19:00:00Z", "links": {"web": {"href": "https://www.espn.com/soccer/"}}, "images": []}]})
print("fixtures written to", OUT, len(list(OUT.glob("*.json"))))
