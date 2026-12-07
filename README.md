# The English Soccer Daily Report

A one-page daily football paper, prepared expressly for Sir Thomas White, in
Manchester United colours. It covers the Premier League, Championship,
League One and League Two:

- **Today**: a written lead story from the day's results, the latest
  headlines, a Manchester United report, the news desk for each league, the
  buzz (transfer talk, managers, injuries), the promotion and relegation races
  with a written take on each, latest scores and what's coming up.
- **Manchester United**: results, fixtures, where they sit, team news, and the
  academy (U21s, U18s, the Premier League 2 table, debuts, players out on loan).
- **One tab per league**: the races, full table with form, results,
  fixtures, goals and assists leaders (with appearances) and news.

## Where the data comes from

Everything is fetched live from ESPN's free public feeds each time the page is
opened, and kept for 30 minutes. There is nothing to schedule: whenever it's
opened, at 9 AM Central or any other time, it shows the latest. The
"Refresh now" button fetches straight away.

The academy and loan notes are the one part kept by hand, in
`data/academy.json`, because no free feed covers them. Edit that file (on
GitHub: open it, press the pencil, save) to update them; the date at the top
(`as_of`) is shown on the page.
The Under-21s goals and assists (`u21_stats`) and each loan player's apps,
goals and assists are hand-tallied too, each with its own as-of date.

## Running it

- On Streamlit Community Cloud: point a new app at this repo, branch `main`,
  file `streamlit_app.py`.
- On a computer: `pip install -r requirements.txt` then
  `streamlit run streamlit_app.py`.
- Offline test with sample data: `python tests/test_app.py`.
