"""English Soccer Daily Report, prepared expressly for Sir Thomas White.

A Streamlit app (Streamlit turns this Python file into a web page) that pulls
fresh scores, tables, scorers, fixtures and news for the Premier League,
Championship, League One and League Two from ESPN every time it loads,
with Manchester United featured up front.
"""
from __future__ import annotations

import html
from datetime import datetime, timedelta, timezone
from pathlib import Path

import streamlit as st

import espn
import report
from espn import CT, LEAGUES, MAN_UTD, MAN_UTD_ID, UK

st.set_page_config(page_title="English Soccer Daily Report", page_icon="⚽", layout="wide")

RED, BLACK, GOLD = "#DA291C", "#111111", "#FBE122"
ZONE_COLOR = {"cl": "#1A7F37", "up": "#1A7F37", "playoff": "#D4A106", "down": "#C8102E"}
ZONE_TINT = {"cl": "#EAF6EC", "up": "#EAF6EC", "playoff": "#FFF7D6", "down": "#FDECEE"}
E = lambda s: html.escape(str(s))

# Shorter names for narrow phone screens (the full name shows on wider screens).
SHORT = {
    "Manchester United": "Man Utd", "Manchester City": "Man City", "Tottenham Hotspur": "Spurs",
    "Brighton & Hove Albion": "Brighton", "Wolverhampton Wanderers": "Wolves", "Nottingham Forest": "Nott'm Forest",
    "AFC Bournemouth": "Bournemouth", "Newcastle United": "Newcastle", "West Ham United": "West Ham",
    "Crystal Palace": "Palace", "Sheffield Wednesday": "Sheff Wed", "Sheffield United": "Sheff Utd",
    "West Bromwich Albion": "West Brom", "Queens Park Rangers": "QPR", "Blackburn Rovers": "Blackburn",
    "Preston North End": "Preston", "Bristol City": "Bristol C", "Bristol Rovers": "Bristol R",
    "Huddersfield Town": "Huddersfield", "Peterborough United": "Peterborough", "Wycombe Wanderers": "Wycombe",
    "Bolton Wanderers": "Bolton", "Milton Keynes Dons": "MK Dons", "Cambridge United": "Cambridge",
    "Northampton Town": "Northampton", "Shrewsbury Town": "Shrewsbury", "Wigan Athletic": "Wigan",
    "Charlton Athletic": "Charlton", "Plymouth Argyle": "Plymouth", "Leyton Orient": "Orient",
    "Accrington Stanley": "Accrington", "Doncaster Rovers": "Doncaster", "Tranmere Rovers": "Tranmere",
    "Forest Green Rovers": "Forest Green", "Cheltenham Town": "Cheltenham", "Harrogate Town": "Harrogate",
    "Crawley Town": "Crawley", "Colchester United": "Colchester", "Gillingham": "Gillingham",
    "Barrow AFC": "Barrow", "Fleetwood Town": "Fleetwood", "Swindon Town": "Swindon", "Salford City": "Salford",
    "Stockport County": "Stockport", "Burton Albion": "Burton", "Rotherham United": "Rotherham",
    "Mansfield Town": "Mansfield", "Lincoln City": "Lincoln", "Exeter City": "Exeter", "Oxford United": "Oxford",
    "Leicester City": "Leicester", "Coventry City": "Coventry", "Ipswich Town": "Ipswich", "Hull City": "Hull",
    "Norwich City": "Norwich", "Stoke City": "Stoke", "Swansea City": "Swansea", "Cardiff City": "Cardiff",
    "Birmingham City": "Birmingham", "Derby County": "Derby", "Luton Town": "Luton", "Leeds United": "Leeds",
    "Aston Villa": "Villa", "Notts County": "Notts Co", "Grimsby Town": "Grimsby", "Carlisle United": "Carlisle",
    "Port Vale": "Port Vale", "Bradford City": "Bradford", "Chesterfield": "Chesterfield",
}


def short_name(name: str) -> str:
    if name in SHORT:
        return SHORT[name]
    for suffix in (" FC", " AFC", " Town", " City", " United", " Athletic", " Rovers", " Wanderers", " Albion"):
        if len(name) > 13 and name.endswith(suffix):
            return name[: -len(suffix)]
    return name


def tn(name: str) -> str:
    """Team name: full on wide screens, short on phones."""
    sn = short_name(name)
    if sn == name:
        return E(name)
    return f'<span class="nm-full">{E(name)}</span><span class="nm-short">{E(sn)}</span>'
CACHE_TTL = 30 * 60  # data is re-fetched at most every 30 minutes

# ------------------------------------------------------------------ styling
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, [class*="css"], .stMarkdown, .stTabs, button {{ font-family: 'Inter', system-ui, sans-serif; }}
.block-container {{ padding-top: 1.2rem; max-width: 1200px; }}
#MainMenu, footer {{ visibility: hidden; }}
.hero {{ background: linear-gradient(120deg, {BLACK} 0%, #2a0a08 55%, {RED} 100%); color: #fff;
  border-radius: 18px; padding: 24px 30px 16px 30px; border-bottom: 5px solid {GOLD}; margin-bottom: 18px; text-align: center; }}
.hero .rule {{ height: 2px; background: {GOLD}; opacity: .85; margin: 0 auto; max-width: 760px; }}
.hero h1 {{ font-size: 2.6rem; font-weight: 800; letter-spacing: -.5px; line-height: 1.1; margin: 12px 0 10px 0; color: #fff; padding: 0; }}
.hero .sub {{ color: {GOLD}; font-weight: 600; font-size: 1.0rem; letter-spacing: .4px; margin: 10px 0 12px 0; font-style: italic; }}
.hero .meta {{ color: #eee; font-size: .82rem; text-transform: uppercase; letter-spacing: 1.2px;
  border-top: 1px solid rgba(255,255,255,.25); padding-top: 9px; display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}
.card {{ background: #fff; border-radius: 14px; padding: 16px 18px; box-shadow: 0 1px 3px rgba(0,0,0,.08);
  border: 1px solid #ececec; margin-bottom: 14px; }}
.card h3 {{ font-size: .78rem; text-transform: uppercase; letter-spacing: 1px; color: #666; margin: 0 0 8px 0; font-weight: 700; }}
.card.red {{ background: {RED}; color: #fff; border: none; }}
.card.red h3 {{ color: {GOLD}; }}
.card.black {{ background: {BLACK}; color: #fff; border: none; }}
.card.black h3 {{ color: {GOLD}; }}
.big {{ font-size: 2.2rem; font-weight: 800; line-height: 1; }}
.muted {{ color: #777; font-size: .85rem; }}
.card.red .muted, .card.black .muted {{ color: #f1f1f1; opacity: .85; }}
.score {{ font-size: 1.25rem; font-weight: 800; }}
.scorers {{ font-size: .8rem; color: #666; margin-top: 2px; }}
.card.red .scorers, .card.black .scorers {{ color: #f5f5f5; }}
table.lt {{ width: 100%; border-collapse: separate; border-spacing: 0; font-size: .88rem; background: #fff;
  border-radius: 12px; overflow: hidden; box-shadow: 0 1px 3px rgba(0,0,0,.08); }}
table.lt th {{ background: {BLACK}; color: #fff; font-weight: 600; padding: 9px 8px; text-align: center; font-size: .78rem;
  text-transform: uppercase; letter-spacing: .5px; }}
table.lt th.l, table.lt td.l {{ text-align: left; }}
table.lt td {{ padding: 7px 8px; text-align: center; border-bottom: 1px solid #f0f0f0; }}
table.lt td.pos {{ font-weight: 700; width: 42px; }}
table.lt td.pts {{ font-weight: 800; }}
table.lt img {{ width: 20px; height: 20px; vertical-align: middle; margin-right: 8px; object-fit: contain; }}
tr.mu td {{ font-weight: 800; }}
tr.mu td.l {{ color: {RED}; }}
.pill {{ display: inline-block; width: 20px; height: 20px; line-height: 20px; border-radius: 5px; color: #fff;
  font-size: .7rem; font-weight: 700; margin-right: 2px; text-align: center; }}
.W {{ background: #1A7F37; }} .D {{ background: #8A8A8A; }} .L {{ background: #C8102E; }}
.legend span {{ display: inline-block; margin-right: 16px; font-size: .82rem; color: #444; }}
.legend i {{ display: inline-block; width: 12px; height: 12px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }}
.fx {{ display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #f0f0f0; }}
.fx:last-child {{ border-bottom: none; }}
.fx .t {{ flex: 1; }} .fx .t.r {{ text-align: right; }}
.fx .mid {{ width: 120px; text-align: center; font-weight: 800; }}
.fx .time {{ font-weight: 600; font-size: .85rem; color: {RED}; }}
.day {{ font-size: .75rem; font-weight: 700; color: #888; text-transform: uppercase; letter-spacing: 1px; margin: 14px 0 4px; }}
.story {{ padding: 10px 0; border-bottom: 1px solid #f0f0f0; }}
.story:last-child {{ border-bottom: none; }}
.story a {{ color: {BLACK}; font-weight: 700; text-decoration: none; }}
.story a:hover {{ color: {RED}; }}
.tag {{ display: inline-block; background: {GOLD}; color: {BLACK}; font-size: .68rem; font-weight: 800; padding: 2px 7px;
  border-radius: 999px; margin-right: 6px; text-transform: uppercase; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; }}
.stTabs [data-baseweb="tab"] {{ background: #fff; border-radius: 10px 10px 0 0; padding: 8px 16px; font-weight: 600; }}
.stTabs [aria-selected="true"] {{ background: {RED}; color: #fff !important; }}

.feature {{ border-radius: 18px; min-height: 340px; padding: 28px; color: #fff; background-size: cover;
  background-position: center; display: flex; flex-direction: column; justify-content: flex-end; margin-bottom: 14px;
  box-shadow: 0 6px 18px rgba(0,0,0,.18); border-bottom: 5px solid {RED}; }}
.feature h2 {{ color: #fff; font-size: 2.0rem; font-weight: 800; line-height: 1.15; margin: 10px 0 8px; }}
.feature p {{ color: #eee; font-size: 1.0rem; margin: 0 0 12px; max-width: 720px; }}
.feature a.more {{ color: {GOLD}; font-weight: 700; text-decoration: none; }}
.card.headlines {{ min-height: 340px; }}
.mufeature {{ background: linear-gradient(120deg, {RED} 0%, #a3170e 55%, {BLACK} 100%); color: #fff; border-radius: 18px;
  padding: 22px 24px; margin: 4px 0 18px; border-left: 8px solid {GOLD}; box-shadow: 0 6px 18px rgba(218,41,28,.25); }}
.mu-head {{ display: flex; align-items: center; gap: 10px; margin-bottom: 14px; }}
.mu-title {{ font-size: 1.5rem; font-weight: 800; letter-spacing: 1px; }}
.mu-grid {{ display: grid; grid-template-columns: 1fr 1.4fr 1.4fr; gap: 18px; }}
.mu-grid > div {{ background: rgba(0,0,0,.22); border-radius: 12px; padding: 14px; }}
.mu-grid h3 {{ font-size: .75rem; text-transform: uppercase; letter-spacing: 1px; color: {GOLD}; margin: 0 0 8px; }}
.mufeature .fx {{ border-bottom: none; padding: 4px 0; }}
.mufeature .muted, .mufeature .scorers {{ color: #f3f3f3; }}
.mufeature .fx .time {{ color: {GOLD}; }}
.mufeature b {{ color: #fff; }}
.mu-news {{ margin-top: 14px; }} .mu-news a {{ color: #fff; font-weight: 700; text-decoration: none; }}
.section-title {{ font-size: 1.05rem; font-weight: 800; margin: 10px 0 10px; padding-left: 10px; border-left: 5px solid {RED}; }}
table.lt.compact {{ box-shadow: none; border: 1px solid #eee; font-size: .82rem; }}
table.lt td.gap {{ color: #aaa; padding: 2px; font-size: .7rem; }}
.nm-short {{ display: none; }}
.feature.written {{ background: linear-gradient(150deg, {BLACK} 0%, #2a0a08 60%, {RED} 100%); justify-content: flex-start;
  min-height: 0; border-bottom: 5px solid {GOLD}; }}
.feature.written p {{ color: #f2f2f2; font-size: 1.02rem; line-height: 1.55; max-width: none; margin: 0 0 10px; }}
.feature.written p:first-of-type::first-letter {{ font-size: 2.6rem; font-weight: 800; float: left; line-height: .9; margin: 4px 8px 0 0; color: {GOLD}; }}
.byline {{ color: {GOLD}; font-size: .75rem; text-transform: uppercase; letter-spacing: 1px; font-weight: 700; margin-top: 4px; }}
.story img.thumb {{ float: right; width: 84px; height: 56px; object-fit: cover; border-radius: 8px; margin: 2px 0 6px 10px; }}
.story::after {{ content: ""; display: block; clear: both; }}
.mu-words p {{ color: #fff; font-size: 1.0rem; line-height: 1.5; margin: 0 0 8px; }}
.mu-words {{ margin-bottom: 14px; }}
.mu-news h3 {{ font-size: .75rem; text-transform: uppercase; letter-spacing: 1px; color: {GOLD}; margin: 6px 0 4px; }}
.mu-news .story {{ border-bottom: 1px solid rgba(255,255,255,.18); }}
.mu-news .story a {{ color: #fff; }}
.race-head {{ display: flex; justify-content: space-between; align-items: baseline; }}
.race-head .left {{ font-size: .78rem; font-weight: 700; color: {RED}; }}
.race-title {{ font-weight: 800; font-size: .92rem; margin: 12px 0 2px; }}
p.take {{ font-size: .9rem; color: #333; margin: 2px 0 8px; line-height: 1.45; }}
table.lt.race {{ box-shadow: none; border: 1px solid #eee; font-size: .84rem; }}
table.lt.race tr.line td {{ border-bottom: 3px dashed {RED}; }}
table.lt td.gap-c {{ font-weight: 700; color: #444; }}
table.lt td.frm {{ white-space: nowrap; }}
.card.buzz {{ border-top: 4px solid {GOLD}; }}
.card.red.written-card p {{ color: #fff; font-size: 1.0rem; line-height: 1.5; margin: 0 0 8px; }}
.loans {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 10px; }}
.loan {{ background: #fff; border: 1px solid #ececec; border-left: 5px solid {RED}; border-radius: 12px; padding: 10px 12px; }}
.loan .lvl {{ float: right; background: {BLACK}; color: {GOLD}; font-size: .66rem; font-weight: 800; padding: 2px 7px; border-radius: 999px; text-transform: uppercase; }}
.loan .club {{ color: {RED}; font-weight: 700; font-size: .85rem; margin: 2px 0 4px; }}
.loan .how {{ font-size: .85rem; color: #444; }}
@media (max-width: 900px) {{ .loans {{ grid-template-columns: 1fr 1fr; }} }}
@media (max-width: 640px) {{ .loans {{ grid-template-columns: 1fr; }} }}
.tw {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
.fx .time .ct {{ color: #666; font-weight: 500; font-size: .78rem; }}
.mufeature .fx .time .ct {{ color: #f3f3f3; }}
.stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }}
.stat {{ background: #fff; border-radius: 12px; padding: 12px 14px; border: 1px solid #ececec; border-top: 4px solid {RED}; }}
.stat .k {{ font-size: .72rem; text-transform: uppercase; letter-spacing: .8px; color: #666; font-weight: 700; }}
.stat .v {{ font-size: 1.6rem; font-weight: 800; color: {BLACK}; margin-top: 2px; }}
@media (max-width: 900px) {{ .mu-grid {{ grid-template-columns: 1fr; }} .feature h2 {{ font-size: 1.5rem; }} .feature {{ min-height: 260px; }} }}
@media (max-width: 640px) {{
  .block-container {{ padding: .6rem .7rem 2rem .7rem !important; }}
  .hero {{ padding: 16px 14px 10px; border-radius: 14px; margin-bottom: 12px; }}
  .hero h1 {{ font-size: 1.55rem; margin: 8px 0 6px; }}
  .hero .sub {{ font-size: .85rem; margin: 6px 0 8px; }}
  .hero .meta {{ justify-content: center; font-size: .72rem; letter-spacing: .8px; }}
  .hide-sm {{ display: none !important; }}
  .nm-full {{ display: none; }} .nm-short {{ display: inline; }}
  .card {{ padding: 12px 12px; border-radius: 12px; margin-bottom: 10px; }}
  .card.headlines {{ min-height: 0; }}
  .feature {{ min-height: 0; padding: 18px 16px; border-radius: 14px; }}
  .feature h2 {{ font-size: 1.3rem; margin: 8px 0 6px; }}
  .feature p {{ font-size: .9rem; }}
  .mufeature {{ padding: 14px 12px; border-radius: 14px; border-left-width: 6px; }}
  .mu-title {{ font-size: 1.1rem; }}
  .mu-grid {{ gap: 10px; }} .mu-grid > div {{ padding: 10px 12px; }}
  .big {{ font-size: 1.7rem; }}
  .stats {{ grid-template-columns: 1fr 1fr; gap: 8px; }}
  .stat .v {{ font-size: 1.3rem; }}
  table.lt {{ font-size: .8rem; }}
  table.lt th {{ padding: 7px 4px; font-size: .68rem; }}
  table.lt td {{ padding: 7px 4px; }}
  table.lt td.pos {{ width: 30px; }}
  table.lt img {{ width: 16px; height: 16px; margin-right: 5px; }}
  .fx {{ padding: 8px 0; gap: 6px; }}
  .fx .t {{ font-size: .86rem; min-width: 0; }}
  .fx .mid {{ width: 72px; flex: 0 0 72px; }}
  .fx .time {{ font-size: .74rem; }} .fx .time .ct {{ font-size: .7rem; }}
  .score {{ font-size: 1.05rem; }}
  .scorers {{ font-size: .7rem; }}
  .legend span {{ margin-right: 10px; font-size: .74rem; }}
  .section-title {{ font-size: .98rem; }}
  .feature.written p {{ font-size: .95rem; }}
  .feature.written p:first-of-type::first-letter {{ font-size: 2.1rem; }}
  .story img.thumb {{ width: 68px; height: 46px; }}
  .mu-words p {{ font-size: .93rem; }}
  table.lt.race {{ font-size: .78rem; }}
  table.lt td.frm .pill {{ width: 15px; height: 15px; line-height: 15px; font-size: .58rem; margin-right: 1px; border-radius: 3px; }}
  p.take {{ font-size: .86rem; }}
  .stTabs [data-baseweb="tab-list"] {{ overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none; }}
  .stTabs [data-baseweb="tab"] {{ padding: 10px 14px; min-height: 44px; font-size: .9rem; white-space: nowrap; flex: 0 0 auto; }}
}}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data
@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_league(code: str) -> dict:
    today = datetime.now(UK).date()
    out = {"rows": [], "recent": [], "upcoming": [], "scorers": [], "news": [], "errors": []}
    try:
        out["rows"] = espn.standings(code)
    except Exception as e:  # keep the page up if one feed fails
        out["errors"].append(f"table ({e.__class__.__name__})")
    out["recent"] = espn.matches_between(code, today - timedelta(days=42), today)
    out["upcoming"] = [m for m in espn.matches_between(code, today, today + timedelta(days=8)) if not m.finished]
    espn.add_form(out["rows"], [m for m in out["recent"] if m.finished])
    for key, fn in (("scorers", espn.top_scorers), ("news", lambda c: espn.news(c, n=12))):
        try:
            out[key] = fn(code)
        except Exception as e:
            out["errors"].append(f"{key} ({e.__class__.__name__})")
    return out


@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_united_news() -> list:
    try:
        return espn.news("eng.1", MAN_UTD_ID, n=15)
    except Exception:
        return []


def find_united(data: dict) -> tuple[str | None, dict | None]:
    for lg in LEAGUES:
        if any(r.team == MAN_UTD for r in data[lg.code]["rows"]):
            return lg.code, data[lg.code]
    return None, None


# ------------------------------------------------------------------ pieces
def form_html(form: list[str]) -> str:
    return "".join(f'<span class="pill {r}">{r}</span>' for r in form) or '<span class="muted">-</span>'


def table_html(lg: espn.League, rows: list, highlight: set[int] | None = None, compact: bool = False) -> str:
    head = ('<tr><th>#</th><th class="l">Team</th><th>P</th><th class="hide-sm">W</th><th class="hide-sm">D</th>'
            '<th class="hide-sm">L</th><th class="hide-sm">GF</th><th class="hide-sm">GA</th><th>GD</th>'
            '<th>Pts</th><th class="hide-sm">Form</th></tr>')
    if compact:
        head = '<tr><th>#</th><th class="l">Team</th><th>P</th><th>GD</th><th>Pts</th></tr>'
    body, prev = [], 0
    for r in rows:
        if highlight and r.pos not in highlight:
            continue
        if compact and prev and r.pos != prev + 1:
            body.append('<tr><td colspan="5" class="gap">· · ·</td></tr>')
        prev = r.pos
        z = espn.zone_for(lg, r.pos)
        style = f'background:{ZONE_TINT[z.kind]};' if z else ""
        bar = f'box-shadow: inset 5px 0 0 {ZONE_COLOR[z.kind]};' if z else ""
        cls = ' class="mu"' if r.team == MAN_UTD else ""
        logo = f'<img src="{E(r.logo)}" alt="">' if r.logo else ""
        ded = f' <span class="muted">(-{r.deduction} pts)</span>' if r.deduction else ""
        if compact:
            body.append(f'<tr{cls} style="{style}"><td class="pos" style="{bar}">{r.pos}</td>'
                        f'<td class="l">{logo}{tn(r.team)}</td><td>{r.played}</td><td>{r.gd:+d}</td><td class="pts">{r.pts}</td></tr>')
            continue
        body.append(
            f'<tr{cls} style="{style}"><td class="pos" style="{bar}">{r.pos}</td>'
            f'<td class="l">{logo}{tn(r.team)}{ded}</td><td>{r.played}</td><td class="hide-sm">{r.won}</td>'
            f'<td class="hide-sm">{r.drawn}</td><td class="hide-sm">{r.lost}</td><td class="hide-sm">{r.gf}</td>'
            f'<td class="hide-sm">{r.ga}</td><td>{r.gd:+d}</td><td class="pts">{r.pts}</td>'
            f'<td class="hide-sm">{form_html(r.form)}</td></tr>')
    return f'<div class="tw"><table class="lt{" compact" if compact else ""}">{head}{"".join(body)}</table></div>'


def legend_html(lg: espn.League) -> str:
    items = "".join(f'<span><i style="background:{ZONE_COLOR[z.kind]}"></i>{E(z.label)} ({z.start}-{z.end})</span>'
                    for z in lg.zones)
    return f'<div class="legend">{items}</div>'


def match_line(m: espn.Match, show_scorers: bool = True) -> str:
    if m.home_score is None:
        uk, ct = espn.time_uk_ct(m.when).split(" · ")
        mid = f'<span class="time">{E(uk)}<br><span class="ct">{E(ct)}</span></span>'
    else:
        live = "" if m.finished else f'<div class="muted">{E(m.detail)}</div>'
        mid = f'<span class="score">{m.home_score} - {m.away_score}</span>{live}'
    hs = f'<div class="scorers">{E(m.scorers("home"))}</div>' if show_scorers and m.goals else ""
    as_ = f'<div class="scorers">{E(m.scorers("away"))}</div>' if show_scorers and m.goals else ""
    b = lambda t: f"<b>{tn(t)}</b>" if t == MAN_UTD else tn(t)
    return (f'<div class="fx"><div class="t r">{b(m.home)}{hs}</div><div class="mid">{mid}</div>'
            f'<div class="t">{b(m.away)}{as_}</div></div>')


def matches_by_day(ms: list, show_scorers: bool = True) -> str:
    out, last = [], None
    for m in ms:
        d = espn.day_label(m.when)
        if d != last:
            out.append(f'<div class="day">{E(d)}</div>')
            last = d
        out.append(match_line(m, show_scorers))
    return '<div class="card">' + "".join(out) + "</div>" if out else '<div class="card muted">Nothing scheduled.</div>'


def stories_html(stories: list, tag: str | None = None) -> str:
    if not stories:
        return '<div class="card muted">No stories right now.</div>'
    items = []
    for s in stories:
        when = espn.day_label(s.published) if s.published else ""
        t = f'<span class="tag">{E(tag)}</span>' if tag else ""
        head = f'<a href="{E(s.url)}" target="_blank">{E(s.headline)}</a>' if s.url else f"<b>{E(s.headline)}</b>"
        items.append(f'<div class="story">{t}{head}<div class="muted">{E(s.summary)} {E(when)}</div></div>')
    return '<div class="card">' + "".join(items) + "</div>"


def card(title: str, body: str, kind: str = "") -> str:
    return f'<div class="card {kind}"><h3>{E(title)}</h3>{body}</div>'


def html_(s: str) -> None:
    st.markdown(s, unsafe_allow_html=True)


def last_round(recent: list) -> list:
    """Results from the most recent round of games (last 4 days with results)."""
    done = [m for m in recent if m.finished]
    if not done:
        return []
    cutoff = done[-1].when - timedelta(days=4)
    return [m for m in done if m.when >= cutoff]


def brief(lg: espn.League, d: dict) -> str:
    rows = d["rows"]
    if not rows:
        return "Table unavailable right now."
    top, second = rows[0], rows[1]
    gap = top.pts - second.pts
    lead = (f"<b>{E(top.team)}</b> lead on {top.pts} pts, "
            + (f"{gap} clear of {E(second.team)}." if gap else f"level with {E(second.team)} on points."))
    down = [z for z in lg.zones if z.kind == "down"][0]
    safe = rows[down.start - 2] if len(rows) >= down.start - 1 else None
    first_down = rows[down.start - 1] if len(rows) >= down.start else None
    bottom = ""
    if safe and first_down:
        g = safe.pts - first_down.pts
        bottom = (f" At the bottom, {E(first_down.team)} sit in the drop zone, "
                  + (f"{g} pts from safety ({E(safe.team)})." if g else f"level on points with {E(safe.team)}."))
    return lead + bottom


def race_table_html(lg: espn.League, race: report.Race) -> str:
    gap_head = {"Title race": "Off top", "Promotion race": "To line", "Relegation": "To line"}.get(race.title, "To line")
    body = []
    for rr in race.rows:
        r = rr.row
        z = espn.zone_for(lg, r.pos)
        style = f'background:{ZONE_TINT[z.kind]};' if z else ""
        bar = f'box-shadow: inset 5px 0 0 {ZONE_COLOR[z.kind]};' if z else ""
        cls = ["mu"] if r.team == MAN_UTD else []
        if r.pos == race.line_after:
            cls.append("line")
        gap = "-" if rr.gap == 0 and race.title == "Title race" else f"{rr.gap:+d}"
        body.append(f'<tr class="{" ".join(cls)}" style="{style}"><td class="pos" style="{bar}">{r.pos}</td>'
                    f'<td class="l">{tn(r.team)}</td><td class="hide-sm">{r.played}</td><td class="pts">{r.pts}</td>'
                    f'<td class="gap-c">{gap}</td><td class="frm">{form_html(r.form)}</td></tr>')
    return (f'<div class="tw"><table class="lt race"><tr><th>#</th><th class="l">Team</th><th class="hide-sm">P</th>'
            f'<th>Pts</th><th>{gap_head}</th><th>Form</th></tr>{"".join(body)}</table></div>')


def race_card(lg: espn.League, d: dict) -> str:
    rc = report.races(lg, d["rows"])
    if not rc:
        return card(lg.name, '<span class="muted">Table unavailable right now.</span>')
    parts = [f'<div class="card race-card"><div class="race-head"><h3>{E(lg.name)}</h3>'
             f'<span class="left">{rc.left} games left</span></div>']
    for race in (rc.top, rc.bottom):
        if not race:
            continue
        parts.append(f'<div class="race-title">{E(race.title)}</div><p class="take">{E(race.take)}</p>'
                     + race_table_html(lg, race))
    for x in rc.extra:
        parts.append(f'<p class="take">{E(x)}</p>')
    parts.append("</div>")
    return "".join(parts)


def written_html(story: report.Story) -> str:
    paras = "".join(f"<p>{E(p)}</p>" for p in story.paragraphs)
    return (f'<div class="feature written"><span class="tag">{E(story.kicker)}</span>'
            f'<h2>{E(story.headline)}</h2>{paras}<div class="byline">The English Soccer Daily Report desk</div></div>')


def news_list_html(items: list, n: int = 4) -> str:
    """items: list of (tag, Story). Headline linked to its source, with the source's own summary."""
    if not items:
        return '<div class="muted">Nothing new right now.</div>'
    out = []
    for tag, s in items[:n]:
        head = f'<a href="{E(s.url)}" target="_blank">{E(s.headline)}</a>' if s.url else f"<b>{E(s.headline)}</b>"
        when = f' · {E(espn.day_label(s.published))}' if s.published else ""
        img = f'<img class="thumb" src="{E(s.image)}" alt="">' if s.image else ""
        summ = "" if s.summary.strip().lower().startswith(s.headline.strip().lower()[:40]) else E(s.summary)
        out.append(f'<div class="story">{img}<span class="tag">{E(tag)}</span>{head}'
                   f'<div class="muted">{summ}{when}</div></div>')
    return "".join(out)


def dedupe(items: list) -> list:
    seen, out = set(), []
    for tag, s in items:
        k = s.headline.strip().lower()
        if k and k not in seen:
            seen.add(k)
            out.append((tag, s))
    return out


# ------------------------------------------------------------------ page
now_ct = datetime.now(CT)
with st.spinner("Fetching the latest from all four leagues..."):
    data = {lg.code: load_league(lg.code) for lg in LEAGUES}
    mu_news = load_united_news()

html_(f"""<div class="hero"><div class="rule"></div>
<h1>The English Soccer Daily Report</h1>
<div class="rule"></div>
<div class="sub">Prepared expressly for Sir Thomas White</div>
<div class="meta"><span>{E(now_ct.strftime('%A, %B %-d, %Y'))}</span><span class="hide-sm">Premier League · Championship · League One · League Two</span></div></div>""")

c1, c2 = st.columns([6, 1])
with c2:
    if st.button("Refresh now", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

tabs = st.tabs(["Today", "Manchester United"] + [lg.short for lg in LEAGUES])

# --- Today: laid out like a newspaper front page. Stories first, tables lower down.
with tabs[0]:
    all_news = []
    for lg in LEAGUES:
        all_news += [(lg.short, s) for s in data[lg.code]["news"]]
    all_news += [("Man Utd", s) for s in mu_news]
    all_news = dedupe(sorted(all_news, key=lambda x: x[1].published or datetime.min.replace(tzinfo=timezone.utc),
                             reverse=True))
    lead = report.lead_story(data, LEAGUES)

    top_l, top_r = st.columns([3, 2])
    with top_l:
        if lead:
            html_(written_html(lead))
        elif all_news:
            tag, s = all_news[0]
            bg = (f"background-image: linear-gradient(180deg, rgba(0,0,0,0) 20%, rgba(0,0,0,.88) 100%), url('{E(s.image)}');"
                  if s.image else "")
            link = f'<a class="more" href="{E(s.url)}" target="_blank">Read the full story</a>' if s.url else ""
            html_(f'<div class="feature" style="{bg}"><span class="tag">Top story · {E(tag)}</span>'
                  f'<h2>{E(s.headline)}</h2><p>{E(s.summary)}</p>{link}</div>')
        else:
            html_(card("Top story", "No stories available right now."))
    with top_r:
        html_(f'<div class="card headlines"><h3>Latest headlines</h3>{news_list_html(all_news, 6)}</div>')
    shown = {s.headline for _, s in all_news[:6]} | {s.headline for s in mu_news[:3]}

    # Manchester United feature box, with a written report
    mu_code, mu = find_united(data)
    if mu:
        mu_lg = espn.BY_CODE[mu_code]
        r = next(x for x in mu["rows"] if x.team == MAN_UTD)
        last = [m for m in mu["recent"] if m.finished and MAN_UTD in (m.home, m.away)]
        nxt = [m for m in mu["upcoming"] if MAN_UTD in (m.home, m.away)]
        words = "".join(f"<p>{E(p)}</p>" for p in report.united_report(mu_lg, mu["rows"], mu["recent"], mu["upcoming"]))
        last_html = (match_line(last[-1]) + f'<div class="muted">{E(espn.day_label(last[-1].when))}</div>') if last else '<div class="muted">No recent result.</div>'
        next_html = (match_line(nxt[0], False) + f'<div class="muted">{E(espn.day_label(nxt[0].when))}</div>') if nxt else '<div class="muted">Next fixture not listed yet.</div>'
        mu_items = news_list_html([("Man Utd", s) for s in mu_news], 3)
        html_(f"""<div class="mufeature"><div class="mu-head"><span class="tag">Featured club</span>
<span class="mu-title">MANCHESTER UNITED</span></div>
<div class="mu-words">{words}</div>
<div class="mu-grid">
 <div><h3>Position</h3><div class="big">{report.ordinal(r.pos)}</div><div class="muted">{r.pts} pts from {r.played} · GD {r.gd:+d}</div>
   <div style="margin-top:10px">{form_html(r.form)}</div></div>
 <div><h3>Last result</h3>{last_html}</div>
 <div><h3>Next match</h3>{next_html}</div>
</div><div class="mu-news"><h3>United news</h3>{mu_items}</div>
<div class="muted" style="margin-top:10px">Academy, loans and more on the Manchester United tab.</div></div>""")

    # The news desk: each league's top stories
    html_('<div class="section-title">The news desk</div>')
    cols = st.columns(2)
    for i, lg in enumerate(LEAGUES):
        with cols[i % 2]:
            items = [(lg.short, s) for s in data[lg.code]["news"] if s.headline not in shown]
            html_(f'<div class="card"><h3>{E(lg.name)}</h3>{news_list_html(items, 4)}</div>')

    # The buzz: transfer talk, managers, injuries
    html_('<div class="section-title">The buzz</div>')
    a, b, c = st.columns(3)
    for col, title, words in ((a, "Transfer talk", espn.KEYWORDS_TRANSFER), (b, "Managers", espn.KEYWORDS_MANAGER),
                              (c, "Injuries", espn.KEYWORDS_INJURY)):
        with col:
            hits = [(t, s) for t, s in all_news if espn.mentions(s, words)]
            html_(f'<div class="card buzz"><h3>{title}</h3>{news_list_html(hits, 5)}</div>')

    # The races, then the latest scores and what's coming up
    html_('<div class="section-title">The races: promotion and relegation</div>')
    cols = st.columns(2)
    for i, lg in enumerate(LEAGUES):
        with cols[i % 2]:
            html_(race_card(lg, data[lg.code]))

    html_('<div class="section-title">Latest scores</div>')
    cols = st.columns(2)
    for i, lg in enumerate(LEAGUES):
        with cols[i % 2]:
            res = "".join(match_line(m) for m in last_round(data[lg.code]["recent"])[::-1][:8])
            html_(f'<div class="card"><h3>{E(lg.name)}</h3>{res or "<span class=muted>No recent games.</span>"}</div>')

    html_('<div class="section-title">Coming up</div>')
    big = sorted([m for lg in LEAGUES for m in data[lg.code]["upcoming"][:3]], key=lambda m: m.when)[:10]
    html_(matches_by_day(big, False))

# --- Manchester United
with tabs[1]:
    mu_code, mu = find_united(data)
    if not mu:
        st.info("Manchester United's table data isn't available right now.")
    else:
        mu_lg = espn.BY_CODE[mu_code]
        rows = mu["rows"]
        r = next(x for x in rows if x.team == MAN_UTD)
        down = [z for z in mu_lg.zones if z.kind == "down"][0]
        safe = rows[down.start - 2]
        if r.pos >= down.start:
            third = ("Gap to safety", f"{safe.pts - r.pts} pts")
        else:
            third = ("Above the drop", f"{r.pts - rows[down.start - 1].pts} pts")
        stats = [("Position", f"{r.pos} of {len(rows)}"), ("Points", f"{r.pts}"), third, ("Goal difference", f"{r.gd:+d}")]
        html_('<div class="stats">' + "".join(f'<div class="stat"><div class="k">{E(k)}</div><div class="v">{E(v)}</div></div>'
                                              for k, v in stats)
              + f'</div><div class="muted" style="margin:-6px 0 12px">From {r.played} games: W{r.won} D{r.drawn} L{r.lost}</div>')

        words = "".join(f"<p>{E(p)}</p>" for p in report.united_report(mu_lg, rows, mu["recent"], mu["upcoming"]))
        html_(f'<div class="card red written-card"><h3>The United report</h3>{words}</div>')
        goals = report.united_goals(mu["recent"])
        league_goals = [(n, g) for n, t, g in mu["scorers"] if t == MAN_UTD]
        sc_rows = "".join(f'<tr><td class="l"><b>{E(n)}</b></td><td class="pts">{g}</td></tr>' for n, g in goals[:8])
        lg_line = (" League scoring chart: " + ", ".join(f"{E(n)} {g}" for n, g in league_goals) + ".") if league_goals else ""
        if goals or league_goals:
            html_(f'<div class="card"><h3>United scorers</h3>'
                  + (f'<div class="tw"><table class="lt compact"><tr><th class="l">Last six weeks</th><th>Goals</th></tr>{sc_rows}</table></div>' if goals else "")
                  + f'<p class="muted" style="margin-top:8px">{lg_line}</p></div>')

        left, right = st.columns([3, 2])
        with left:
            html_("<h4>Recent results (latest first)</h4>")
            mine = [m for m in mu["recent"] if m.finished and MAN_UTD in (m.home, m.away)][::-1][:6]
            html_(matches_by_day(mine))
            html_("<h4>Coming up</h4>")
            html_(matches_by_day([m for m in mu["upcoming"] if MAN_UTD in (m.home, m.away)], False))
        with right:
            html_("<h4>Where they sit</h4>")
            near = set(range(max(1, r.pos - 4), min(len(rows), r.pos + 3) + 1))
            html_(table_html(mu_lg, rows, near))
            html_(legend_html(mu_lg))

        html_("<h4>Team news, injuries and transfers</h4>")
        html_(stories_html(mu_news))

        st.divider()
        html_("<h3 style='margin-bottom:0'>Academy and young players</h3>")
        ac = espn.load_academy(Path(__file__).parent / "data" / "academy.json")
        if ac:
            cols = st.columns(len(ac.get("teams", [])) or 1)
            for col, t in zip(cols, ac.get("teams", [])):
                with col:
                    html_(card(t["team"], E(t["latest"])))
            html_(card("First-team debuts", E(ac.get("debuts", ""))))
            u21 = ac.get("u21_table") or {}
            if u21.get("rows"):
                t_rows = "".join(
                    f'<tr class="{"mu" if "Manchester United" in t else ""}"><td class="pos">{p}</td><td class="l">{E(t)}</td>'
                    f'<td>{pl}</td><td class="pts">{pts}</td></tr>' for p, t, pl, pts in u21["rows"])
                html_(f'<div class="card"><h3>{E(u21.get("title", "Under-21s table"))}</h3><div class="tw"><table class="lt compact">'
                      f'<tr><th>#</th><th class="l">Team</th><th>P</th><th>Pts</th></tr>{t_rows}</table></div>'
                      f'<p class="muted" style="margin-top:6px">{E(u21.get("note", ""))}</p></div>')
            loans = "".join(
                f'<div class="loan"><div class="who"><b>{E(l["player"])}</b>{" (" + str(l["age"]) + ")" if l.get("age") else ""}'
                f'<span class="lvl">{E(l["level"])}</span></div><div class="club">{E(l["club"])}</div>'
                f'<div class="how">{E(l["status"])}</div></div>'
                for l in ac.get("loans", []))
            html_(f'<h4>Out on loan</h4><div class="loans">{loans}</div>')
            html_(f'<p class="muted" style="margin-top:8px">Academy notes as of {E(ac.get("as_of", ""))}. {E(ac.get("note", ""))}</p>')
        academy_news = espn.tagged(mu_news, ("academy", "youth", "under-18", "under-21", "u18", "u21", "loan", "debut", "teenager", "prospect"))
        if academy_news:
            html_("<h4>Latest youth and loan stories</h4>" + stories_html(academy_news))

# --- League tabs
for tab, lg in zip(tabs[2:], LEAGUES):
    with tab:
        d = data[lg.code]
        if d["errors"]:
            st.warning("Some data couldn't be loaded just now: " + ", ".join(d["errors"]) + ". Try Refresh now.")
        html_(card("The story", brief(lg, d)))
        t_race, t_table, t_res, t_fix, t_sc, t_news = st.tabs(["Races", "Table", "Results", "Fixtures", "Top scorers", "News"])
        with t_race:
            html_(race_card(lg, d))
        with t_table:
            html_(legend_html(lg))
            html_(table_html(lg, d["rows"]))
            html_(f'<p class="muted" style="margin-top:8px">{E(lg.note)} Form shows the last five league games, newest on the right.</p>')
        with t_res:
            html_(matches_by_day(last_round(d["recent"])[::-1]))
        with t_fix:
            html_(matches_by_day(d["upcoming"], False))
        with t_sc:
            if d["scorers"]:
                rows_html = "".join(f'<tr><td class="pos">{i}</td><td class="l"><b>{E(n)}</b></td><td class="l">{tn(t)}</td>'
                                    f'<td class="pts">{g}</td></tr>' for i, (n, t, g) in enumerate(d["scorers"], 1))
                html_(f'<div class="tw"><table class="lt"><tr><th>#</th><th class="l">Player</th><th class="l">Team</th><th>Goals</th></tr>{rows_html}</table></div>')
            else:
                st.info("Top scorers aren't available right now.")
        with t_news:
            html_(stories_html(d["news"]))

html_(f'<p class="muted" style="text-align:center;margin-top:24px">Scores, tables, scorers and news from ESPN. '
      f'Times shown in UK and US Central. Page loaded {E(now_ct.strftime("%-I:%M %p"))} CT.</p>')
