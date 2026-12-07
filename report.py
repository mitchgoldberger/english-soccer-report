"""The writing desk: turns the day's tables and results into short written
stories (the lead story, a take on every promotion and relegation race, and a
United report). Plain Python, no Streamlit, so it can be tested on its own."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta

import espn
from espn import MAN_UTD

GAMES = {"eng.1": 38, "eng.2": 46, "eng.3": 46, "eng.4": 46}


def ordinal(n: int) -> str:
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def results_for(team: str, matches: list) -> list[str]:
    return [r for r in (m.result_for(team) for m in matches) if r]


def streak(team: str, matches: list) -> tuple[str, int]:
    """Current run, newest first: ('W', 4) = four wins in a row; ('U', 6) = six without a win."""
    res = results_for(team, matches)[::-1]
    if not res:
        return "", 0
    wins = 0
    for r in res:
        if r != "W":
            break
        wins += 1
    if wins:
        return "W", wins
    winless = 0
    for r in res:
        if r == "W":
            break
        winless += 1
    return "U", winless


def form_points(form: list[str]) -> int:
    return sum(3 if r == "W" else 1 if r == "D" else 0 for r in form)


def last_round(recent: list) -> list:
    done = [m for m in recent if m.finished]
    if not done:
        return []
    cutoff = done[-1].when - timedelta(days=4)
    return [m for m in done if m.when >= cutoff]


# ------------------------------------------------------------------ races
@dataclass
class RaceRow:
    row: espn.Row
    gap: int          # points to the line (positive = clear of it, negative = short of it)
    left: int


@dataclass
class Race:
    title: str
    rows: list[RaceRow]
    line_after: int   # draw a line under this position
    take: str


@dataclass
class LeagueRaces:
    league: espn.League
    left: int
    top: Race | None = None
    bottom: Race | None = None
    extra: list[str] = field(default_factory=list)


def _zone(lg, kind):
    return next((z for z in lg.zones if z.kind == kind), None)


def races(lg: espn.League, rows: list[espn.Row]) -> LeagueRaces | None:
    if len(rows) < 6:
        return None
    total = GAMES.get(lg.code, 46)
    left_of = lambda r: max(total - r.played, 0)
    leader = rows[0]
    out = LeagueRaces(lg, left_of(leader))
    upz = _zone(lg, "cl") or _zone(lg, "up")
    poz = _zone(lg, "playoff")
    down = _zone(lg, "down")

    # Top of the table
    if lg.code == "eng.1":
        chasers = [r for r in rows[:6] if leader.pts - r.pts <= 9] or rows[:2]
        top_rows = rows[: max(len(chasers), 2)]
        second = rows[1]
        gap = leader.pts - second.pts
        best = max(top_rows, key=lambda r: (len(r.form) >= 3, form_points(r.form)))
        if gap >= 1:
            take = f"{leader.team} lead by {plural(gap, 'point')} from {second.team} with {out.left} to play."
        else:
            take = f"{leader.team} and {second.team} are level on {leader.pts} points with {out.left} to play."
        if len(best.form) >= 3 and best is not leader:
            take += f" {best.team} are the form side up here, {form_points(best.form)} points from their last {len(best.form)}."
        elif len(leader.form) >= 3:
            take += f" The leaders have {form_points(leader.form)} points from their last {len(leader.form)}."
        rr = [RaceRow(r, r.pts - leader.pts, left_of(r)) for r in top_rows]
        out.top = Race("Title race", rr, 0, take)
        if upz:
            last_in = rows[upz.end - 1]
            first_out = rows[upz.end] if len(rows) > upz.end else None
            if first_out:
                g = last_in.pts - first_out.pts
                out.extra.append(f"Top four: {last_in.team} hold {ordinal(upz.end)} place, "
                                 + (f"{plural(g, 'point')} ahead of {first_out.team}." if g else f"level on points with {first_out.team}."))
    else:
        end = (poz.end if poz else upz.end) + 1
        top_rows = rows[: min(end, len(rows))]
        auto_last = rows[upz.end - 1]
        auto_next = rows[upz.end]
        g = auto_last.pts - auto_next.pts
        take = (f"{leader.team} top the table on {leader.pts} points. "
                + (f"The automatic places end with {auto_last.team} in {ordinal(upz.end)}, "
                   f"{plural(g, 'point')} clear of {auto_next.team}." if g else
                   f"{auto_last.team} and {auto_next.team} are level on points for the last automatic place."))
        if poz and len(rows) > poz.end:
            pl_last, pl_next = rows[poz.end - 1], rows[poz.end]
            g2 = pl_last.pts - pl_next.pts
            take += (f" In the play-off scrap, {pl_next.team} are {plural(g2, 'point')} off {ordinal(poz.end)} place."
                     if g2 else f" {pl_next.team} are level on points with {pl_last.team} for the last play-off spot.")
        rr = [RaceRow(r, r.pts - (auto_next.pts if r.pos <= upz.end else auto_last.pts), left_of(r)) for r in top_rows]
        out.top = Race("Promotion race", rr, upz.end, take)

    # Bottom of the table
    if down and len(rows) >= down.start:
        safe = rows[down.start - 2]
        first_down = rows[down.start - 1]
        bottom_rows = rows[max(down.start - 4, 0):]
        g = safe.pts - first_down.pts
        worst = min(bottom_rows, key=lambda r: form_points(r.form) if len(r.form) >= 3 else 99)
        foot = rows[-1]
        take = (f"{first_down.team} sit {ordinal(first_down.pos)}, "
                + (f"{plural(g, 'point')} from safety, with {safe.team} just above the line." if g else
                   f"level on points with {safe.team} just above the line."))
        adrift = safe.pts - foot.pts
        if foot is not first_down and adrift >= 6:
            take += f" {foot.team} are {adrift} adrift at the bottom."
        if len(worst.form) >= 3 and form_points(worst.form) <= 3:
            take += f" {worst.team} have {plural(form_points(worst.form), 'point')} from their last {len(worst.form)}."
        rr = [RaceRow(r, r.pts - (safe.pts if r.pos >= down.start else first_down.pts), left_of(r)) for r in bottom_rows]
        title = "Relegation" if lg.code != "eng.4" else "Drop out of the Football League"
        out.bottom = Race(title, rr, down.start - 1, take)
    return out


# ------------------------------------------------------------------ lead story
@dataclass
class Story:
    kicker: str
    headline: str
    paragraphs: list[str]


def _pos(rows, team):
    return next((r.pos for r in rows if r.team == team), None)


def lead_story(data: dict, leagues: list[espn.League]) -> Story | None:
    """data[code] has 'rows' and 'recent'. Picks the day's biggest news from the numbers."""
    shocks, thrashings, runs = [], [], []
    for lg in leagues:
        d = data.get(lg.code) or {}
        rows, recent = d.get("rows") or [], d.get("recent") or []
        n = len(rows) or 24
        for m in last_round(recent):
            if m.home_score is None or m.home_score == m.away_score:
                continue
            win, lose = (m.home, m.away) if m.home_score > m.away_score else (m.away, m.home)
            pw, pl_ = _pos(rows, win), _pos(rows, lose)
            margin = abs(m.home_score - m.away_score)
            weight = 3 if lg.code == "eng.1" else 1
            if pw and pl_ and pw - pl_ >= n // 3:
                shocks.append(((pw - pl_) * weight, lg, m, win, lose, pw, pl_))
            if margin >= 3:
                thrashings.append(((margin * 10 + m.home_score + m.away_score) * weight, lg, m, win, lose))
        for r in rows:
            kind, k = streak(r.team, recent)
            if (kind == "W" and k >= 4) or (kind == "U" and k >= 6):
                runs.append((k * (2 if lg.code == "eng.1" else 1), lg, r, kind, k))

    def score(m):
        return f"{m.home} {m.home_score}-{m.away_score} {m.away}"

    paras, headline, kicker = [], None, "The lead"
    if shocks:
        shocks.sort(key=lambda x: x[0], reverse=True)
        _, lg, m, win, lose, pw, pl_ = shocks[0]
        headline = f"{win} stun {lose}"
        kicker = f"Shock of the day · {lg.short}"
        paras.append(f"The result of the day came in the {lg.name}, where {ordinal(pw)}-placed {win} beat "
                     f"{ordinal(pl_)}-placed {lose}. It finished {score(m)}.")
    if thrashings:
        thrashings.sort(key=lambda x: x[0], reverse=True)
        _, lg, m, win, lose = thrashings[0]
        if not headline:
            margin = abs(m.home_score - m.away_score)
            headline = f"{win} put {margin} past {lose}"
            kicker = f"Result of the day · {lg.short}"
        scorers = m.scorers("home" if win == m.home else "away")
        paras.append(f"The biggest win was in the {lg.name}: {score(m)}."
                     + (f" Scorers for {win}: {scorers}." if scorers else ""))
    pl = data.get("eng.1", {}).get("rows") or []
    if len(pl) >= 2:
        g = pl[0].pts - pl[1].pts
        if not headline:
            headline = f"{pl[0].team} " + ("stay top" if g else "level at the top")
            kicker = "Premier League"
        paras.append(f"At the top of the Premier League, {pl[0].team} have {pl[0].pts} points, "
                     + (f"{plural(g, 'point')} clear of {pl[1].team}." if g else f"level with {pl[1].team}."))
    if runs:
        runs.sort(key=lambda x: x[0], reverse=True)
        bits = []
        for _, lg, r, kind, k in runs[:3]:
            bits.append(f"{r.team} ({lg.short}) have won {k} in a row" if kind == "W"
                        else f"{r.team} ({lg.short}) are {k} games without a win")
        paras.append("Runs to watch: " + "; ".join(bits) + ".")
    if not headline:
        return None
    return Story(kicker, headline, paras)


# ------------------------------------------------------------------ United
def united_goals(matches: list) -> list[tuple[str, int]]:
    count: dict[str, int] = {}
    for m in matches:
        if not m.finished or MAN_UTD not in (m.home, m.away):
            continue
        uid = m.home_id if m.home == MAN_UTD else m.away_id
        for g in m.goals:
            if g.team_id == uid and not g.og:
                count[g.player] = count.get(g.player, 0) + 1
    return sorted(count.items(), key=lambda x: (-x[1], x[0]))


def united_report(lg: espn.League, rows: list, recent: list, upcoming: list) -> list[str]:
    r = next((x for x in rows if x.team == MAN_UTD), None)
    if not r:
        return []
    mine = [m for m in recent if m.finished and MAN_UTD in (m.home, m.away)]
    nxt = [m for m in upcoming if MAN_UTD in (m.home, m.away)]
    total = GAMES.get(lg.code, 38)
    out = []
    down = _zone(lg, "down")
    line = f"United are {ordinal(r.pos)} in the {lg.name} on {r.pts} points from {r.played} games, with {total - r.played} to play."
    if down and len(rows) >= down.start:
        if r.pos >= down.start:
            line += f" They are {plural(rows[down.start - 2].pts - r.pts, 'point')} from safety."
        else:
            line += f" They are {plural(r.pts - rows[down.start - 1].pts, 'point')} above the drop zone."
    out.append(line)
    if mine:
        m = mine[-1]
        res = m.result_for(MAN_UTD)
        word = {"W": "beat", "L": "lost to", "D": "drew with"}[res]
        opp = m.away if m.home == MAN_UTD else m.home
        us, them = (m.home_score, m.away_score) if m.home == MAN_UTD else (m.away_score, m.home_score)
        sc = m.scorers("home" if m.home == MAN_UTD else "away")
        out.append(f"Last time out they {word} {opp} {us}-{them}" + (f", with goals from {sc}." if sc and us else "."))
        kind, k = streak(MAN_UTD, recent)
        if kind == "W" and k >= 2:
            out.append(f"That's {k} wins in a row.")
        elif kind == "U" and k >= 3:
            out.append(f"They are {k} games without a win.")
    if nxt:
        m = nxt[0]
        opp = m.away if m.home == MAN_UTD else m.home
        op = _pos(rows, opp)
        where = "at home to" if m.home == MAN_UTD else "away to"
        out.append(f"Next up: {where} {opp}" + (f", who are {ordinal(op)}" if op else "")
                   + f", {espn.day_label(m.when)} ({espn.time_uk_ct(m.when)}).")
    return out
