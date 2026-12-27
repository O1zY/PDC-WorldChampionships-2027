# World Darts Championship 2027: round-by-round forecast

Can a model built on scoring averages call the World Darts Championship, and does it get better as the tournament goes on?

From the last 32 onwards, the model gives every match a winner and a chance **before the round starts**. After the round it takes in the results, updates every player's rating, and calls the next one. Later rounds stay blank until the real players are known.

**Live page:** https://o1zy.github.io/PDC-WorldChampionships-2027/ (source: `docs/index.html`). To run it locally: `python -m http.server --directory docs`, then open http://localhost:8000.

![Last 32 picks](assets/images/last-32.png)

## Last 32 forecast

Locked on 27 December 2026 at 11:09 GMT, before the first match at 12:45. The frozen file is `data/forecasts/round3.json`.

| Pick | Chance | Opponent | Bookmaker chance for the pick |
|---|---|---|---|
| Luke Littler | 95% | Scott Williams | 90% |
| Luke Humphries | 91% | Ritchie Edhouse | 90% |
| Michael van Gerwen | 85% | Ryan Joyce | 77% |
| Kevin Doets | 83% | Cor Dekker | 86% |
| Stephen Bunting | 83% | Raymond van Barneveld | 79% |
| Gian van Veen | 79% | Daryl Gurney | 83% |
| Rob Cross | 78% | Callan Rydz | 69% |
| Jermaine Wattimena | 71% | Adam Gawlas | 71% |
| Ross Smith | 71% | Niels Zonneveld | 66% |
| Gary Anderson | 66% | Justin Hood | 67% |
| Niko Springer | 65% | Alan Soutar | 55% |
| Man Lok Leung | 64% | Cam Crabtree | 45% |
| Max Hopp | 58% | Dave Chisnall | 53% |
| Martin Schindler | 52% | Krzysztof Ratajski | 58% |
| Andrew Gilding | 52% | Archie Self | 40% |
| Beau Greaves | 52% | Jack Drayton | 67% |

The model and the bookmakers pick different winners in two matches: Gilding v Self and Leung v Crabtree.

## Scorecard

| Round | Right | Type |
|---|---|---|
| Round 1 | 48 of 64 | Worked out afterwards, using only pre-match data |
| Round 2 | 20 of 32 | Worked out afterwards, using only pre-match data |
| Last 32 | to be played | Forecast locked before play |

## How it works

1. **Scoring rating.** Every player is rated on three-dart average across about 5,100 matches since late 2022. A weighted ridge regression separates how good the player is from how high-scoring the event was. Older matches count less (600-day half-life).
2. **Chance of a set.** The gap between two ratings goes into a logistic regression, fitted on set scores from the 2022 to 2026 World Championships.
3. **Chance of the match.** The set chance is played out over the round's format: first to 4 sets in the last 32 and last 16, then 5, 6 and 7.
4. **Learning between rounds.** Every new average goes into the ratings at four times normal weight, the set model is refitted with the new results, and the next round is forecast.

## Does it work?

Tested by leaving out one World Championship at a time, 2022 to 2026, and using only what was known before each round.

| Test | Result |
|---|---|
| Winners called, last 32 onwards | 108 of 152 (71%) |
| Brier score, last 32 onwards | 0.192 (a coin toss scores 0.250; lower is better) |
| When it said 80 to 90% | the favourite won 81% of the time (31 matches) |
| Against backing the higher seed | about level at picking winners: 98 v 97 of the same 141 matches |

The model's edge over seeding is in knowing how sure to be, not in picking more winners.

**How much should this tournament count?** I tested giving matches at the current championship extra weight (Brier score, last 32 onwards):

| Ignore them | Same as others | 2 times | **4 times** | 8 times | 16 times |
|---|---|---|---|---|---|
| 0.208 | 0.196 | 0.193 | **0.192** | 0.194 | 0.201 |

**What didn't help:** adding seeding and winning margins once scoring was known, and letting the model rewrite its own confidence after a round of upsets.

## Limits

- Checkout percentage isn't in the data, so the model only sees scoring.
- Some players have very few recorded matches. Jack Drayton and Archie Self came into the last 32 with two each.
- The 2025 UK Open has only 10 matches in the data, and one 2023 Players Championship weekend is missing.
- The extra weight and half-life were chosen on the same past championships the test scores come from, so those scores are slightly flattering. The locked forecasts are the fair test.

## Project layout

| Path | What it is |
|---|---|
| `src/parse_wiki.py` | Raw Wikipedia pages to one row per match |
| `src/model.py` | Ratings, set model, match chances |
| `src/forecast.py` | Forecasts a round and freezes it; refuses to overwrite |
| `src/backtest.py`, `src/evaluate.py`, `src/learning.py`, `src/weight_test.py` | The tests above |
| `src/build_page.py`, `src/share.js` | Page data and the share image |
| `data/processed/matches.csv` | About 6,000 parsed matches with averages |
| `data/forecasts/` | Frozen forecasts, one per round |

## Running a round

```bash
pip install -r requirements.txt
# save the latest wikitext of the 2027 championship page into data/raw/wiki/, then:
python src/parse_wiki.py
python src/forecast.py 4 --freeze   # 3 = last 32, 4 = last 16, 5 = quarters, 6 = semis, 7 = final
python src/build_page.py
```

## Sources

Match scores and averages, including the page text in `data/raw/wiki/`: Wikipedia, CC BY-SA 4.0. Photos: Wikimedia Commons, credited one by one on the page and in `data/photos/players.json`. Bookmaker chances are Paddy Power prices with the margin removed, shown for comparison and never used by the model.
