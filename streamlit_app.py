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

import importlib

import espn
import report

# Streamlit Cloud can keep an older copy of espn.py / report.py in memory after
# an update, so a new function looks "missing". Reload them if that happens.
if not all(hasattr(espn, f) for f in ("leaders", "Leader", "news", "standings")):
    espn = importlib.reload(espn)
if not hasattr(report, "races"):
    report = importlib.reload(report)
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
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,600;0,700;0,800;0,900;1,500&family=Inter:wght@400;500;600;700;800&display=swap');
:root {{ --red: {RED}; --black: {BLACK}; --gold: {GOLD}; --rule: #E3E3E3; }}
html, body, [class*="css"], .stMarkdown, .stTabs, button {{ font-family: 'Inter', system-ui, sans-serif; color: {BLACK}; }}
.stApp {{ background: #FFFFFF; }}
/* Hide Streamlit's own chrome so the masthead sits at the top */
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], .stAppDeployButton,
#MainMenu, footer, [data-testid="stStatusWidget"] {{ display: none !important; visibility: hidden !important; height: 0 !important; }}
.block-container {{ padding-top: 2.2rem; max-width: 1180px; }}
.serif {{ font-family: 'Playfair Display', Georgia, 'Times New Roman', serif; }}

/* Masthead: a broadsheet nameplate */
.hero {{ background: #fff; text-align: center; padding: 0 0 6px; margin-bottom: 14px; border-top: 6px solid {RED}; }}
.hero .top-rule {{ height: 1px; background: {BLACK}; margin-top: 10px; }}
.hero h1 {{ font-family: 'Playfair Display', Georgia, serif; font-weight: 900; font-size: 3.1rem; letter-spacing: -.5px;
  line-height: 1.05; color: {BLACK}; margin: 14px 0 8px; padding: 0; }}
.hero .double {{ border-top: 3px solid {BLACK}; border-bottom: 1px solid {BLACK}; height: 4px; }}
.hero .gold {{ height: 4px; background: {GOLD}; margin-top: 3px; }}
.hero .sub {{ font-family: 'Playfair Display', Georgia, serif; font-style: italic; font-weight: 500; font-size: 1.15rem;
  color: {BLACK}; margin: 10px 0 8px; }}
.hero .meta {{ color: #333; font-size: .76rem; text-transform: uppercase; letter-spacing: 1.6px; font-weight: 600;
  border-top: 1px solid {BLACK}; border-bottom: 1px solid {BLACK}; padding: 7px 4px; display: flex; justify-content: space-between; gap: 10px; flex-wrap: wrap; }}

/* Cards: white, black text, solid United accents */
.card {{ background: #fff; border: 1px solid var(--rule); border-top: 3px solid {BLACK}; border-radius: 4px; padding: 14px 16px; margin-bottom: 14px; }}
.card h3 {{ font-size: .74rem; text-transform: uppercase; letter-spacing: 1.4px; color: {RED}; margin: 0 0 8px; font-weight: 800; }}
.card.red, .card.black {{ border-top: 4px solid {RED}; }}
.card.written-card {{ border: 2px solid {RED}; border-top: 6px solid {RED}; }}
.card.written-card p {{ color: {BLACK}; font-size: 1.0rem; line-height: 1.6; margin: 0 0 8px; }}
.card.buzz {{ border-top: 4px solid {GOLD}; }}
.big {{ font-family: 'Playfair Display', Georgia, serif; font-size: 2.3rem; font-weight: 900; line-height: 1; color: {RED}; }}
.muted {{ color: #555; font-size: .85rem; }}
.score {{ font-size: 1.2rem; font-weight: 800; color: {BLACK}; }}
.scorers {{ font-size: .78rem; color: #555; margin-top: 2px; }}
.section-title {{ font-family: 'Playfair Display', Georgia, serif; font-size: 1.45rem; font-weight: 800; color: {BLACK};
  margin: 22px 0 12px; padding-bottom: 6px; border-bottom: 3px solid {BLACK}; position: relative; }}
.section-title::after {{ content: ""; position: absolute; left: 0; bottom: -6px; width: 72px; height: 3px; background: {RED}; }}

/* Tables */
table.lt {{ width: 100%; border-collapse: collapse; font-size: .88rem; background: #fff; border: 1px solid var(--rule); }}
table.lt th {{ background: {BLACK}; color: #fff; font-weight: 600; padding: 8px 8px; text-align: center; font-size: .72rem;
  text-transform: uppercase; letter-spacing: .6px; border-bottom: 3px solid {GOLD}; }}
table.lt th.l, table.lt td.l {{ text-align: left; }}
table.lt td {{ padding: 7px 8px; text-align: center; border-bottom: 1px solid #EFEFEF; color: {BLACK}; }}
table.lt td.pos {{ font-weight: 700; width: 40px; }}
table.lt td.pts {{ font-weight: 800; }}
table.lt img {{ width: 20px; height: 20px; vertical-align: middle; margin-right: 8px; object-fit: contain; }}
tr.mu td {{ font-weight: 800; }}
tr.mu td.l {{ color: {RED}; }}
table.lt.compact, table.lt.race {{ font-size: .84rem; }}
table.lt td.gap {{ color: #999; padding: 2px; font-size: .7rem; }}
table.lt td.gap-c {{ font-weight: 700; }}
table.lt td.frm {{ white-space: nowrap; }}
table.lt.race tr.line td {{ border-bottom: 2px solid {RED}; }}
.pill {{ display: inline-block; width: 20px; height: 20px; line-height: 20px; border-radius: 3px; color: #fff;
  font-size: .68rem; font-weight: 700; margin-right: 2px; text-align: center; }}
.W {{ background: #1A7F37; }} .D {{ background: #8A8A8A; }} .L {{ background: {RED}; }}
.legend span {{ display: inline-block; margin-right: 16px; font-size: .8rem; color: #333; }}
.legend i {{ display: inline-block; width: 12px; height: 12px; margin-right: 6px; vertical-align: -1px; }}

/* Matches */
.fx {{ display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #EFEFEF; }}
.fx:last-child {{ border-bottom: none; }}
.fx .t {{ flex: 1; }} .fx .t.r {{ text-align: right; }}
.fx .mid {{ width: 120px; text-align: center; font-weight: 800; }}
.fx .time {{ font-weight: 700; font-size: .84rem; color: {RED}; }}
.fx .time .ct {{ color: #555; font-weight: 500; font-size: .76rem; }}
.day {{ font-size: .72rem; font-weight: 800; color: {BLACK}; text-transform: uppercase; letter-spacing: 1.2px; margin: 14px 0 4px;
  padding-bottom: 3px; border-bottom: 2px solid {GOLD}; display: inline-block; }}

/* Stories */
.story {{ padding: 10px 0; border-bottom: 1px solid #EFEFEF; }}
.story:last-child {{ border-bottom: none; }}
.story a, .story b {{ font-family: 'Playfair Display', Georgia, serif; color: {BLACK}; font-weight: 700; font-size: 1.02rem;
  text-decoration: none; line-height: 1.3; }}
.story a:hover {{ color: {RED}; text-decoration: underline; }}
.story img.thumb {{ float: right; width: 84px; height: 56px; object-fit: cover; margin: 2px 0 6px 10px; }}
.story::after {{ content: ""; display: block; clear: both; }}
.tag {{ display: inline-block; background: {GOLD}; color: {BLACK}; font-size: .64rem; font-weight: 800; padding: 2px 7px;
  margin-right: 6px; text-transform: uppercase; letter-spacing: .6px; vertical-align: 2px; }}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{ gap: 2px; border-bottom: 3px solid {BLACK}; }}
.stTabs [data-baseweb="tab"] {{ background: #fff; padding: 8px 16px; font-weight: 700; color: {BLACK}; border-radius: 0; }}
.stTabs [aria-selected="true"] {{ background: {RED}; color: #fff !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background: {GOLD}; }}

/* The lead story */
.feature {{ background: #fff; border: 2px solid {BLACK}; border-top: 6px solid {RED}; padding: 22px 24px 18px; margin-bottom: 14px; }}
.feature img.lead-img {{ width: 100%; max-height: 300px; object-fit: cover; margin: 6px 0 12px; }}
.feature h2 {{ font-family: 'Playfair Display', Georgia, serif; color: {BLACK}; font-size: 2.3rem; font-weight: 800;
  line-height: 1.12; margin: 10px 0 12px; }}
.feature p {{ color: {BLACK}; font-size: 1.04rem; line-height: 1.65; margin: 0 0 10px; }}
.feature.written p:first-of-type::first-letter {{ font-family: 'Playfair Display', Georgia, serif; font-size: 3.2rem; font-weight: 900;
  float: left; line-height: .85; margin: 6px 8px 0 0; color: {RED}; }}
.feature a.more {{ color: {RED}; font-weight: 700; text-decoration: none; }}
.byline {{ color: #555; font-size: .72rem; text-transform: uppercase; letter-spacing: 1.4px; font-weight: 700; margin-top: 8px;
  padding-top: 8px; border-top: 1px solid var(--rule); }}
.card.headlines {{ min-height: 0; }}

/* Manchester United box */
.mufeature {{ background: #fff; border: 2px solid {RED}; margin: 6px 0 18px; }}
.mu-head {{ background: {RED}; padding: 10px 16px; display: flex; align-items: center; gap: 10px; border-bottom: 4px solid {GOLD}; }}
.mu-title {{ font-family: 'Playfair Display', Georgia, serif; font-size: 1.5rem; font-weight: 900; color: #fff; letter-spacing: .5px; }}
.mu-body {{ padding: 16px 18px; }}
.mu-words p {{ color: {BLACK}; font-size: 1.0rem; line-height: 1.6; margin: 0 0 8px; }}
.mu-words {{ margin-bottom: 14px; }}
.mu-grid {{ display: grid; grid-template-columns: 1fr 1.4fr 1.4fr; gap: 14px; }}
.mu-grid > div {{ background: #fff; border: 1px solid var(--rule); border-top: 3px solid {BLACK}; padding: 12px 14px; }}
.mu-grid h3, .mu-news h3 {{ font-size: .72rem; text-transform: uppercase; letter-spacing: 1.4px; color: {RED}; margin: 0 0 8px; font-weight: 800; }}
.mufeature .fx {{ border-bottom: none; padding: 4px 0; }}
.mu-news {{ margin-top: 16px; }}

/* United tab, races, academy */
.stats {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }}
.stat {{ background: #fff; border: 1px solid var(--rule); border-top: 4px solid {RED}; padding: 12px 14px; }}
.stat .k {{ font-size: .7rem; text-transform: uppercase; letter-spacing: 1px; color: #555; font-weight: 700; }}
.stat .v {{ font-family: 'Playfair Display', Georgia, serif; font-size: 1.8rem; font-weight: 900; color: {BLACK}; margin-top: 2px; }}
.race-head {{ display: flex; justify-content: space-between; align-items: baseline; }}
.race-head .left {{ font-size: .74rem; font-weight: 800; color: {BLACK}; background: {GOLD}; padding: 2px 8px; }}
.race-title {{ font-family: 'Playfair Display', Georgia, serif; font-weight: 800; font-size: 1.08rem; margin: 14px 0 2px; }}
p.take {{ font-size: .92rem; color: {BLACK}; margin: 2px 0 8px; line-height: 1.5; }}
.loans {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 10px; }}
.loan {{ background: #fff; border: 1px solid var(--rule); border-left: 5px solid {RED}; padding: 10px 12px; }}
.loan .lvl {{ float: right; background: {GOLD}; color: {BLACK}; font-size: .64rem; font-weight: 800; padding: 2px 7px; text-transform: uppercase; }}
.loan .club {{ color: {RED}; font-weight: 700; font-size: .85rem; margin: 2px 0 4px; }}
.loan .lstat {{ font-family: 'Playfair Display', Georgia, serif; font-weight: 700; font-size: .95rem; color: {BLACK};
  border-top: 2px solid {GOLD}; padding-top: 5px; margin: 4px 0 2px; }}
.loan .how {{ font-size: .86rem; color: {BLACK}; }}
.nm-short {{ display: none; }}
.tw {{ width: 100%; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
h4 {{ font-family: 'Playfair Display', Georgia, serif; font-weight: 800; }}

@media (max-width: 900px) {{ .mu-grid {{ grid-template-columns: 1fr; }} .loans {{ grid-template-columns: 1fr 1fr; }}
  .feature h2 {{ font-size: 1.8rem; }} }}
@media (max-width: 640px) {{
  .block-container {{ padding: 3.4rem .8rem 2rem .8rem !important; }}
  .hero h1 {{ font-size: 1.9rem; margin: 10px 0 6px; }}
  .hero .sub {{ font-size: .98rem; }}
  .hero .meta {{ justify-content: center; font-size: .68rem; letter-spacing: 1px; }}
  .hide-sm {{ display: none !important; }}
  .nm-full {{ display: none; }} .nm-short {{ display: inline; }}
  .card {{ padding: 12px 12px; margin-bottom: 10px; }}
  .feature {{ padding: 16px 14px 12px; }}
  .feature h2 {{ font-size: 1.45rem; }}
  .feature p {{ font-size: .96rem; }}
  .feature.written p:first-of-type::first-letter {{ font-size: 2.5rem; }}
  .mu-head {{ padding: 8px 12px; }} .mu-title {{ font-size: 1.15rem; }}
  .mu-body {{ padding: 12px 12px; }}
  .mu-words p {{ font-size: .95rem; }}
  .big {{ font-size: 1.8rem; }}
  .stats {{ grid-template-columns: 1fr 1fr; gap: 8px; }}
  .stat .v {{ font-size: 1.4rem; }}
  .loans {{ grid-template-columns: 1fr; }}
  .section-title {{ font-size: 1.2rem; margin-top: 18px; }}
  table.lt {{ font-size: .8rem; }}
  table.lt th {{ padding: 7px 4px; font-size: .64rem; }}
  table.lt td {{ padding: 7px 4px; }}
  table.lt td.pos {{ width: 28px; }}
  table.lt img {{ width: 16px; height: 16px; margin-right: 5px; }}
  table.lt td.frm .pill {{ width: 15px; height: 15px; line-height: 15px; font-size: .56rem; margin-right: 1px; }}
  .fx {{ gap: 6px; }}
  .fx .t {{ font-size: .86rem; min-width: 0; }}
  .fx .mid {{ width: 72px; flex: 0 0 72px; }}
  .fx .time {{ font-size: .74rem; }} .fx .time .ct {{ font-size: .7rem; }}
  .score {{ font-size: 1.05rem; }}
  .scorers {{ font-size: .7rem; }}
  .story a, .story b {{ font-size: .96rem; }}
  .story img.thumb {{ width: 68px; height: 46px; }}
  p.take {{ font-size: .88rem; }}
  .legend span {{ margin-right: 10px; font-size: .72rem; }}
  .stTabs [data-baseweb="tab-list"] {{ overflow-x: auto; flex-wrap: nowrap; scrollbar-width: none; }}
  .stTabs [data-baseweb="tab"] {{ padding: 10px 14px; min-height: 44px; font-size: .9rem; white-space: nowrap; flex: 0 0 auto; }}
}}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ data
@st.cache_data(ttl=CACHE_TTL, show_spinner=False)
def load_league(code: str) -> dict:
    """Every feed is fetched on its own, so one that fails (or a missing
    function) leaves that part blank instead of taking the page down."""
    today = datetime.now(UK).date()
    out = {"rows": [], "recent": [], "upcoming": [], "scorers": [], "news": [], "errors": [],
           "leaders": {"scorers": [], "assists": [], "assists_derived": True, "pool": []}}

    def soft(key, fn):
        try:
            return fn()
        except Exception as e:  # keep the page up if one feed fails
            out["errors"].append(f"{key} ({e.__class__.__name__})")
            return None

    out["rows"] = soft("table", lambda: espn.standings(code)) or []
    out["recent"] = soft("results", lambda: espn.matches_between(code, today - timedelta(days=42), today)) or []
    out["upcoming"] = soft("fixtures", lambda: [m for m in espn.matches_between(code, today, today + timedelta(days=8))
                                                if not m.finished]) or []
    soft("form", lambda: espn.add_form(out["rows"], [m for m in out["recent"] if m.finished]))
    out["leaders"] = soft("goals and assists", lambda: espn.leaders(code)) or out["leaders"]
    out["news"] = soft("news", lambda: espn.news(code, n=12)) or []
    out["scorers"] = [(x.name, x.team, x.goals or 0) for x in out["leaders"].get("scorers", [])]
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


def dash(v) -> str:
    return "–" if v is None else str(v)


def leaders_html(ld: dict) -> str:
    """Two tables: top scorers and top assists, each with appearances."""
    def tbl(title, rows, key):
        if not rows:
            return f'<div class="card"><h3>{title}</h3><span class="muted">Not available right now.</span></div>'
        body = "".join(f'<tr><td class="pos">{i}</td><td class="l"><b>{E(x.name)}</b></td><td class="l">{tn(x.team)}</td>'
                       f'<td class="hide-sm">{dash(x.apps)}</td><td class="{"pts" if key == "g" else ""}">{dash(x.goals)}</td>'
                       f'<td class="{"pts" if key == "a" else ""}">{dash(x.assists)}</td></tr>'
                       for i, x in enumerate(rows, 1))
        return (f'<div class="card"><h3>{title}</h3><div class="tw"><table class="lt"><tr><th>#</th><th class="l">Player</th>'
                f'<th class="l">Team</th><th class="hide-sm">Apps</th><th>G</th><th>A</th></tr>{body}</table></div></div>')
    note = ('<p class="muted" style="margin-top:6px">Assist leaders are ranked from the players on ESPN\'s scoring chart, '
            'so a player with assists but few goals may be missing.</p>') if ld.get("assists_derived") and ld.get("assists") else ""
    return tbl("Top scorers", ld.get("scorers", []), "g") + tbl("Top assists", ld.get("assists", []), "a") + note


def league_rows():
    """Leagues two to a row, in pyramid order. Each row gets its own columns, so on a
    phone (where columns stack) they still read Premier League, Championship,
    League One, League Two, top to bottom."""
    for i in range(0, len(LEAGUES), 2):
        pair = LEAGUES[i:i + 2]
        yield from zip(pair, st.columns(2))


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

html_(f"""<div class="hero"><div class="top-rule"></div>
<h1>The English Soccer Daily Report</h1>
<div class="double"></div><div class="gold"></div>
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
            img = f'<img class="lead-img" src="{E(s.image)}" alt="">' if s.image else ""
            link = f'<a class="more" href="{E(s.url)}" target="_blank">Read the full story</a>' if s.url else ""
            html_(f'<div class="feature"><span class="tag">Top story · {E(tag)}</span>'
                  f'<h2>{E(s.headline)}</h2>{img}<p>{E(s.summary)}</p>{link}</div>')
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
<span class="mu-title">Manchester United</span></div>
<div class="mu-body"><div class="mu-words">{words}</div>
<div class="mu-grid">
 <div><h3>Position</h3><div class="big">{report.ordinal(r.pos)}</div><div class="muted">{r.pts} pts from {r.played} · GD {r.gd:+d}</div>
   <div style="margin-top:10px">{form_html(r.form)}</div></div>
 <div><h3>Last result</h3>{last_html}</div>
 <div><h3>Next match</h3>{next_html}</div>
</div><div class="mu-news"><h3>United news</h3>{mu_items}</div>
<div class="muted" style="margin-top:10px">Academy, loans and more on the Manchester United tab.</div></div></div>""")

    # The news desk: each league's top stories
    html_('<div class="section-title">The news desk</div>')
    for lg, col in league_rows():
        with col:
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
    for lg, col in league_rows():
        with col:
            html_(race_card(lg, data[lg.code]))

    html_('<div class="section-title">Latest scores</div>')
    for lg, col in league_rows():
        with col:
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
        html_(f'<div class="card written-card"><h3>The United report</h3>{words}</div>')
        goals = report.united_goals(mu["recent"])
        mu_pool = sorted([x for x in mu["leaders"]["pool"] if x.team == MAN_UTD],
                         key=lambda x: (-(x.goals or 0), -(x.assists or 0)))
        sc_rows = "".join(f'<tr><td class="l"><b>{E(n)}</b></td><td class="pts">{g}</td></tr>' for n, g in goals[:8])
        if goals or mu_pool:
            season = ""
            if mu_pool:
                season = ('<div class="tw"><table class="lt compact"><tr><th class="l">League season</th><th>Apps</th><th>Goals</th><th>Assists</th></tr>'
                          + "".join(f'<tr><td class="l"><b>{E(x.name)}</b></td><td>{dash(x.apps)}</td>'
                                    f'<td class="pts">{dash(x.goals)}</td><td class="pts">{dash(x.assists)}</td></tr>' for x in mu_pool)
                          + '</table></div><p class="muted" style="margin-top:6px">United players on ESPN\'s league scoring and assist charts.</p>')
            html_(f'<div class="card"><h3>United goals and assists</h3>{season}'
                  + (f'<div class="tw" style="margin-top:10px"><table class="lt compact"><tr><th class="l">Scorers, last six weeks</th><th>Goals</th></tr>{sc_rows}</table></div>' if goals else "")
                  + '</div>')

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
            us = ac.get("u21_stats") or {}
            if us.get("players"):
                p_rows = "".join(
                    f'<tr><td class="l"><b>{E(x["player"])}</b>'
                    + (f'<div class="scorers">{E(x["note"])}</div>' if x.get("note") else "")
                    + f'</td><td>{dash(x.get("apps"))}</td><td class="pts">{x["goals"]}</td><td class="pts">{x["assists"]}</td></tr>'
                    for x in us["players"])
                html_(f'<div class="card"><h3>{E(us.get("title", "Under-21s stats"))}</h3>'
                      f'<p class="muted" style="margin:0 0 8px">{E(us.get("covers", ""))}</p>'
                      f'<div class="tw"><table class="lt compact"><tr><th class="l">Player</th><th>Apps</th><th>G</th><th>A</th></tr>{p_rows}</table></div>'
                      f'<p class="muted" style="margin-top:8px"><b>Goalkeepers:</b> {E(us.get("keepers", ""))}</p>'
                      f'<p class="muted">As of {E(us.get("as_of", ""))}. {E(us.get("source", ""))} {E(us.get("caveat", ""))}</p></div>')

            def loan_stats(l):
                if l.get("apps") is None:
                    return ""
                line = f'{l["apps"]} apps · {l.get("goals", 0)} goals · {l.get("assists", 0)} assists'
                return (f'<div class="lstat">{E(line)}</div>'
                        + (f'<div class="scorers">{E(l["stats_note"])}</div>' if l.get("stats_note") else ""))
            loans = "".join(
                f'<div class="loan"><div class="who"><b>{E(l["player"])}</b>{" (" + str(l["age"]) + ")" if l.get("age") else ""}'
                f'<span class="lvl">{E(l["level"])}</span></div><div class="club">{E(l["club"])}</div>'
                f'{loan_stats(l)}<div class="how">{E(l["status"])}</div></div>'
                for l in ac.get("loans", []))
            html_(f'<h4>Out on loan</h4><div class="loans">{loans}</div>')
            if ac.get("loan_stats_as_of"):
                html_(f'<p class="muted">Loan stats as of {E(ac["loan_stats_as_of"])}, all competitions. {E(ac.get("loan_stats_source", ""))}</p>')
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
        t_race, t_table, t_res, t_fix, t_sc, t_news = st.tabs(["Races", "Table", "Results", "Fixtures", "Goals & assists", "News"])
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
            html_(leaders_html(d["leaders"]))
        with t_news:
            html_(stories_html(d["news"]))

html_(f'<p class="muted" style="text-align:center;margin-top:24px">Scores, tables, scorers and news from ESPN. '
      f'Times shown in UK and US Central. Page loaded {E(now_ct.strftime("%-I:%M %p"))} CT.</p>')
