"""Data layer for the English Soccer Daily Report.

Pulls everything live from ESPN's free public feeds (no key needed):
standings, scores and scorers, fixtures, top scorers and news, for the
Premier League, Championship, League One and League Two.
No Streamlit code in here, so it can be tested on its own.
"""
from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

UK = ZoneInfo("Europe/London")
CT = ZoneInfo("America/Chicago")
SITE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
STANDINGS = "https://site.api.espn.com/apis/v2/sports/soccer"
HEADERS = {"User-Agent": "english-soccer-daily-report/1.0"}
# For tests: point this at a folder of saved JSON files instead of the internet.
FIXTURE_DIR = os.environ.get("ESDR_FIXTURES")

MAN_UTD = "Manchester United"
MAN_UTD_ID = "360"


@dataclass
class Zone:
    start: int
    end: int
    kind: str  # "cl", "up", "playoff", "down"
    label: str


@dataclass
class League:
    code: str
    name: str
    short: str
    zones: list[Zone]
    note: str


LEAGUES = [
    League("eng.1", "Premier League", "PL",
           [Zone(1, 4, "cl", "Champions League"), Zone(18, 20, "down", "Relegation")],
           "Top four qualify for the Champions League. Bottom three go down."),
    League("eng.2", "EFL Championship", "Championship",
           [Zone(1, 2, "up", "Automatic promotion"), Zone(3, 8, "playoff", "Play-offs"),
            Zone(22, 24, "down", "Relegation")],
           "Top two go up. Third to eighth (six teams from 2026-27) go into the play-offs. Bottom three go down."),
    League("eng.3", "EFL League One", "League One",
           [Zone(1, 2, "up", "Automatic promotion"), Zone(3, 6, "playoff", "Play-offs"),
            Zone(21, 24, "down", "Relegation")],
           "Top two go up. Third to sixth go into the play-offs. Bottom four go down."),
    League("eng.4", "EFL League Two", "League Two",
           [Zone(1, 3, "up", "Automatic promotion"), Zone(4, 7, "playoff", "Play-offs"),
            Zone(23, 24, "down", "Relegation")],
           "Top three go up. Fourth to seventh go into the play-offs. Bottom two drop out of the Football League."),
]
BY_CODE = {lg.code: lg for lg in LEAGUES}


def zone_for(league: League, pos: int) -> Zone | None:
    return next((z for z in league.zones if z.start <= pos <= z.end), None)


# ---------------------------------------------------------------- fetching
def _get(url: str, params: dict | None = None, timeout: int = 15) -> dict:
    if FIXTURE_DIR:
        key = url.rsplit("/sports/soccer/", 1)[-1].replace("/", "_")
        if params:
            key += "_" + "_".join(f"{k}-{v}" for k, v in sorted(params.items()))
        path = Path(FIXTURE_DIR) / f"{key}.json"
        return json.loads(path.read_text()) if path.exists() else {}
    r = requests.get(url, params=params, headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _stat(entry: dict, name: str, default=0):
    for s in entry.get("stats", []):
        if s.get("name") == name:
            return s.get("value", default)
    return default


@dataclass
class Row:
    pos: int
    team: str
    team_id: str
    logo: str
    played: int
    won: int
    drawn: int
    lost: int
    gf: int
    ga: int
    gd: int
    pts: int
    deduction: int = 0
    form: list[str] = field(default_factory=list)


def standings(code: str) -> list[Row]:
    data = _get(f"{STANDINGS}/{code}/standings")
    groups = data.get("children") or [data]
    entries = (groups[0].get("standings") or {}).get("entries", [])
    rows = []
    for e in entries:
        t = e.get("team", {})
        logos = t.get("logos") or []
        rows.append(Row(
            pos=int(_stat(e, "rank")),
            team=t.get("displayName", "?"),
            team_id=str(t.get("id", "")),
            logo=logos[0].get("href", "") if logos else "",
            played=int(_stat(e, "gamesPlayed")),
            won=int(_stat(e, "wins")),
            drawn=int(_stat(e, "ties")),
            lost=int(_stat(e, "losses")),
            gf=int(_stat(e, "pointsFor")),
            ga=int(_stat(e, "pointsAgainst")),
            gd=int(_stat(e, "pointDifferential")),
            pts=int(_stat(e, "points")),
            deduction=int(_stat(e, "deductions")),
        ))
    rows.sort(key=lambda r: (r.pos or 99, -r.pts))
    for i, r in enumerate(rows, 1):  # rank can be missing early in a season
        r.pos = r.pos or i
    return rows


@dataclass
class Goal:
    minute: str
    player: str
    team_id: str
    pen: bool = False
    og: bool = False


@dataclass
class Match:
    when: datetime
    league: str
    home: str
    away: str
    home_id: str
    away_id: str
    home_score: int | None
    away_score: int | None
    state: str  # "pre", "in", "post"
    detail: str
    goals: list[Goal] = field(default_factory=list)

    @property
    def finished(self) -> bool:
        return self.state == "post"

    def result_for(self, team: str) -> str | None:
        if not self.finished or team not in (self.home, self.away):
            return None
        mine, theirs = ((self.home_score, self.away_score) if team == self.home
                        else (self.away_score, self.home_score))
        return "W" if mine > theirs else "L" if mine < theirs else "D"

    def scorers(self, side: str) -> str:
        tid = self.home_id if side == "home" else self.away_id
        parts = []
        for g in self.goals:
            if g.team_id != tid:
                continue
            tag = " pen" if g.pen else " og" if g.og else ""
            parts.append(f"{g.player} {g.minute}{tag}")
        return ", ".join(parts)


def _parse_event(ev: dict, code: str) -> Match | None:
    try:
        comp = ev["competitions"][0]
        sides = {c["homeAway"]: c for c in comp["competitors"]}
        h, a = sides["home"], sides["away"]
        status = (ev.get("status") or comp.get("status") or {}).get("type", {})
        state = status.get("state", "pre")
        goals = []
        for d in comp.get("details", []):
            if not d.get("scoringPlay"):
                continue
            who = (d.get("athletesInvolved") or [{}])[0].get("displayName", "")
            goals.append(Goal(
                minute=(d.get("clock") or {}).get("displayValue", ""),
                player=who.split()[-1] if who else "?",
                team_id=str((d.get("team") or {}).get("id", "")),
                pen=bool(d.get("penaltyKick")),
                og=bool(d.get("ownGoal")),
            ))
        score = lambda c: int(c["score"]) if state != "pre" and str(c.get("score", "")).isdigit() else None
        return Match(
            when=datetime.fromisoformat(ev["date"].replace("Z", "+00:00")),
            league=code,
            home=h["team"]["displayName"], away=a["team"]["displayName"],
            home_id=str(h["team"].get("id", "")), away_id=str(a["team"].get("id", "")),
            home_score=score(h), away_score=score(a),
            state=state, detail=status.get("shortDetail", ""), goals=goals,
        )
    except (KeyError, IndexError, TypeError, ValueError):
        return None


def scoreboard_day(code: str, day: date) -> list[Match]:
    data = _get(f"{SITE}/{code}/scoreboard", {"dates": day.strftime("%Y%m%d")})
    return [m for m in (_parse_event(e, code) for e in data.get("events", [])) if m]


def matches_between(code: str, start: date, end: date) -> list[Match]:
    """Every match from start to end inclusive, one day per request (in parallel)."""
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    out: list[Match] = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for ms in pool.map(lambda d: _safe(scoreboard_day, code, d), days):
            out.extend(ms or [])
    seen, uniq = set(), []
    for m in sorted(out, key=lambda m: m.when):
        k = (m.home, m.away, m.when.date())
        if k not in seen:
            seen.add(k)
            uniq.append(m)
    return uniq


def _safe(fn, *a):
    try:
        return fn(*a)
    except Exception:
        return []


@dataclass
class Leader:
    name: str
    team: str
    goals: int | None
    assists: int | None
    apps: int | None


def _num(v) -> int | None:
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def _leader(l: dict) -> tuple[Leader, int | None]:
    ath = l.get("athlete") or {}
    team = (ath.get("team") or l.get("team") or {}).get("displayName", "")
    stats = {}
    for st_ in ath.get("statistics") or l.get("statistics") or []:
        if isinstance(st_, dict) and st_.get("name"):
            stats[st_["name"]] = _num(st_.get("value"))
    return Leader(ath.get("displayName", "?"), team, stats.get("totalGoals"),
                  stats.get("goalAssists"), stats.get("appearances")), _num(l.get("value"))


def leaders(code: str, n: int = 10) -> dict:
    """Goal and assist leaders. ESPN's statistics feed always has a goals list; each
    player in it carries goals, assists and appearances. If ESPN also sends an
    assists list we use it; if not, assist leaders are ranked from the players ESPN lists."""
    data = _get(f"{SITE}/{code}/statistics")
    goals, assists = [], []
    for s in data.get("stats", []):
        name = (s.get("name") or "").lower()
        for l in s.get("leaders", []):
            ld, value = _leader(l)
            if "goal" in name and "assist" not in name:
                if ld.goals is None:
                    ld.goals = value
                goals.append(ld)
            elif "assist" in name:
                if ld.assists is None:
                    ld.assists = value
                assists.append(ld)
    derived = not assists
    if derived:
        assists = sorted((g for g in goals if g.assists), key=lambda g: (-g.assists, -(g.goals or 0)))
    pool = {(x.name, x.team): x for x in goals + assists}
    return {"scorers": goals[:n], "assists": assists[:n], "assists_derived": derived, "pool": list(pool.values())}


def top_scorers(code: str, n: int = 10) -> list[tuple[str, str, int]]:
    return [(x.name, x.team, x.goals or 0) for x in leaders(code, n)["scorers"]]


@dataclass
class Story:
    headline: str
    summary: str
    published: datetime | None
    url: str
    image: str = ""


def news(code: str, team_id: str | None = None, n: int = 8) -> list[Story]:
    params = {"limit": 30}
    if team_id:
        params["team"] = team_id
    data = _get(f"{SITE}/{code}/news", params)
    out = []
    for a in data.get("articles", [])[:n]:
        pub = a.get("published")
        try:
            pub_dt = datetime.fromisoformat(pub.replace("Z", "+00:00")) if pub else None
        except ValueError:
            pub_dt = None
        imgs = a.get("images") or []
        out.append(Story(a.get("headline", ""), a.get("description", ""), pub_dt,
                         ((a.get("links") or {}).get("web") or {}).get("href", ""),
                         imgs[0].get("url", "") if imgs else ""))
    return out


# ---------------------------------------------------------------- derived
def add_form(rows: list[Row], matches: list[Match], last: int = 5) -> None:
    for r in rows:
        res = [m.result_for(r.team) for m in matches]
        r.form = [x for x in res if x][-last:]


def time_uk_ct(dt: datetime) -> str:
    uk, ct = dt.astimezone(UK), dt.astimezone(CT)
    f = lambda d: d.strftime("%I:%M %p").lstrip("0")
    return f"{f(uk)} UK · {f(ct)} CT"


def day_label(dt: datetime) -> str:
    d = dt.astimezone(UK)
    return d.strftime("%a %d %b").replace(" 0", " ")


KEYWORDS_MANAGER = ("sack", "appoint", "manager", "head coach", "boss", "interim", "parted", "resign")
KEYWORDS_INJURY = ("injur", "ruled out", "out for", "hamstring", "knee", "ankle", "calf", "fracture", "surgery")


def mentions(story: Story, words: tuple[str, ...]) -> bool:
    """True if the headline or summary has a word that starts with one of `words`."""
    import re
    text = (story.headline + " " + story.summary).lower()
    return any(re.search(r"\b" + re.escape(w), text) for w in words)


def tagged(stories: list[Story], words: tuple[str, ...]) -> list[Story]:
    return [s for s in stories if mentions(s, words)]


def load_academy(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
KEYWORDS_TRANSFER = ("transfer", "signing", "signs ", "sign ", "bid", "deal", "target", "january window", "loan", "linked", "move for",
                     "contract", "transfer fee", "talks", "agree", "release clause")
