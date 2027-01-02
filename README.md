# World Darts Championship 2027: round-by-round forecast

Can a model built on scoring averages and checkout percentage call the World Darts Championship, and does it get better as the tournament goes on?

From the last 32 onwards, the model gives every match a winner and a chance **before the round starts**. After the round it takes in the results, updates every player's rating, and calls the next one. Later rounds stay blank until the real players are known.

**Live page:** https://o1zy.github.io/PDC-WorldChampionships-2027/ (source: `docs/index.html`). To run it locally: `python -m http.server --directory docs`, then open http://localhost:8000.

![Semi-final picks, model against bookies](assets/images/semi-finals.png)

## Last 32 forecast

These used scoring averages only; finishing joined the model for the last 16. Locked on 27 December 2026 at 11:09 GMT, before the first match at 12:45. The frozen file is `data/forecasts/round3.json`.

| When (GMT) | Pick | Chance | Opponent | Bookmaker chance for the pick |
|---|---|---|---|---|
| Sun 27 Dec, 22:15 | Luke Littler | 95% | Scott Williams | 90% |
| Mon 28 Dec, 20:45 | Luke Humphries | 91% | Ritchie Edhouse | 90% |
| Tue 29 Dec, 19:15 | Michael van Gerwen | 85% | Ryan Joyce | 77% |
| Sun 27 Dec, 14:15 | Kevin Doets | 83% | Cor Dekker | 86% |
| Tue 29 Dec, 15:45 | Stephen Bunting | 83% | Raymond van Barneveld | 79% |
| Mon 28 Dec, 22:15 | Gian van Veen | 79% | Daryl Gurney | 83% |
| Sun 27 Dec, 15:45 | Rob Cross | 78% | Callan Rydz | 69% |
| Sun 27 Dec, 12:45 | Jermaine Wattimena | 71% | Adam Gawlas | 71% |
| Mon 28 Dec, 19:15 | Ross Smith | 71% | Niels Zonneveld | 66% |
| Mon 28 Dec, 15:45 | Gary Anderson | 66% | Justin Hood | 67% |
| Mon 28 Dec, 12:45 | Niko Springer | 65% | Alan Soutar | 55% |
| Tue 29 Dec, 12:45 | Man Lok Leung | 64% | Cam Crabtree | 45% |
| Tue 29 Dec, 14:15 | Max Hopp | 58% | Dave Chisnall | 53% |
| Sun 27 Dec, 19:15 | Martin Schindler | 52% | Krzysztof Ratajski | 58% |
| Mon 28 Dec, 14:15 | Andrew Gilding | 52% | Archie Self | 40% |
| Sun 27 Dec, 20:45 | Beau Greaves | 52% | Jack Drayton | 67% |

The model and the bookmakers pick different winners in two matches: Gilding v Self and Leung v Crabtree.

## Scorecard

<!-- score -->
| Round | Model right | Bookies' favourites right | Type |
|---|---|---|---|
| Round 1 | 48 of 64 |  | Worked out afterwards, using only pre-match data |
| Round 2 | 20 of 32 |  | Worked out afterwards, using only pre-match data |
| Last 32 | 10 of 16 | 10 | Called before play |
| Last 16 | 6 of 8 | 7 | Called before play |
| Quarter-finals | 3 of 4 | 3 | Called before play |
| **All forecasts called before play** | **19 of 28** | 20 | |
<!-- /score -->

<!-- picks -->
### Semi-finals

| When (GMT) | Model's pick | Opponent | Model | Bookies, same player | Average only | Result |
|---|---|---|---|---|---|---|
| Sat 2 Jan, 21:45 | Luke Littler | Luke Humphries | 73% | 70% | 72% |  |
| Sat 2 Jan, 19:50 | Ross Smith | Ryan Joyce | 84% | 81% | 85% |  |

### Quarter-finals

| When (GMT) | Model's pick | Opponent | Model | Bookies, same player | Average only | Result |
|---|---|---|---|---|---|---|
| Fri 1 Jan, 21:00 | Luke Littler | Rob Cross | 84% | 79% | 85% | Right, 5-3 |
| Fri 1 Jan, 19:15 | Luke Humphries | Andrew Gilding | 93% | 91% | 93% | Right, 5-1 |
| Fri 1 Jan, 14:30 | Gary Anderson | Ross Smith | 64% | 57% | 64% | Wrong, 2-5 |
| Fri 1 Jan, 12:45 | Ryan Joyce | Alan Soutar | 55% | 51% | 50% | Right, 5-1 |

### Last 16

| When (GMT) | Model's pick | Opponent | Model | Bookies, same player | Average only | Result |
|---|---|---|---|---|---|---|
| Tue 29 Dec, 22:15 | Luke Littler | Cor Dekker | 97% | 95% | 97% | Right, 4-1 |
| Tue 29 Dec, 20:45 | Rob Cross | Beau Greaves | 64% | 65% | 62% | Right, 4-2 |
| Wed 30 Dec, 20:45 | Luke Humphries | Jermaine Wattimena | 87% | 80% | 86% | Right, 4-1 |
| Wed 30 Dec, 14:15 | Martin Schindler | Andrew Gilding | 67% | 70% | 67% | Wrong, 3-4 |
| Wed 30 Dec, 15:45 | Gary Anderson | Daryl Gurney | 81% | 80% | 82% | Right, 4-0 |
| Wed 30 Dec, 19:15 | Ross Smith | Stephen Bunting | 55% | 60% | 54% | Right, 4-2 |
| Wed 30 Dec, 12:45 | Alan Soutar | Cam Crabtree | 60% | 60% | 63% | Right, 4-3 |
| Wed 30 Dec, 22:15 | Dave Chisnall | Ryan Joyce | 51% | 42% | 55% | Wrong, 3-4 |
<!-- /picks -->

## How it works

1. **Scoring rating.** Every player is rated on three-dart average across about 5,100 matches since late 2022. A weighted ridge regression separates how good the player is from how high-scoring the event was. Older matches count less (600-day half-life).
2. **Finishing rating (from the last 16).** Every player is also rated on checkout percentage, from about 4,900 matches, in a similar way, weighted by darts thrown at doubles. This tournament counts at normal weight here.
3. **Chance of a set.** The gaps between two players on both ratings go into a logistic regression, fitted on set scores from the 2022 to 2026 World Championships and this one so far. It learns how much each rating should count: currently 0.71 for scoring and 0.11 for finishing.
4. **Chance of the match.** The set chance is played out over the round's format: first to 4 sets in the last 32 and last 16, then 5, 6 and 7.
5. **Learning between rounds.** Every new average goes into the ratings at four times normal weight, the set model is refitted with the new results, and the next round is forecast.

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

**Would a random forest or gradient boosting do better?** I tested both against this model on the same matches (`src/challengers.py`). They were given more to work with: winning-margin ratings, seeding, amount of evidence and match format. The versions below were also trained on every event since 2022, about 5,600 matches.

| Last 32 onwards, 152 matches | Winners called | Brier | Log loss |
|---|---|---|---|
| **This model (ridge + logistic regression)** | 108 | **0.192** | **0.561** |
| Best random forest | 109 | 0.200 | 0.586 |
| Best gradient boosting | 109 | 0.196 | 0.577 |
| Half this model, half best gradient boosting | 110 | 0.192 | 0.564 |

They call one or two more winners, which is well within luck, but give less accurate chances. Trained only on past World Championships (502 matches), they did clearly worse. So the simpler model stays.

**Does finishing help?** Added on 29 December, after the last 32 (`src/finishing.py`). I built a checkout rating for every player from about 4,900 matches and 150,000 darts at doubles, then added it to the model.

| Winners called | All rounds (502) | Last 32 on (152) | Last 16 on (75) |
|---|---|---|---|
| Average only | 346 | 108 | 55 |
| **Average + checkout % (main model from the last 16)** | 347 | 108 | 55 |
| Checkout % only | 285 | 90 | 48 |

Log loss is level too: 0.561 without it and 0.561 with it from the last 32 on. Doubles do decide matches: at the last eight championships the better finisher on the day won 584 of 778. But a player's checkout rate is hard to know in advance. From 2025 to 2026 it carried over about half as well as their average did (correlation 0.34 against 0.68), and the average already drops with every missed double.

So finishing neither helps nor hurts much. It went into the main model from the last 16, with the small weight the model gave it. Both versions of the last 16 were locked before that round began: the main model in `data/forecasts_finishing/`, average only in `data/forecasts/`. They pick the same eight winners, and both chances are in the last 16 table above so they can be compared.

**What didn't help:** adding seeding and winning margins once scoring was known, and letting the model rewrite its own confidence after a round of upsets.

## Limits

- Checkout percentage covers about 80 events rather than every match.
- The other tests in this section and on the page were run on the average-only version. Adding finishing changes them very little.
- Some players have very few recorded matches. Jack Drayton and Archie Self came into the last 32 with two each.
- The 2025 UK Open has only 10 matches in the data, and one 2023 Players Championship weekend is missing.
- The extra weight and half-life were chosen on the same past championships the test scores come from, so those scores are slightly flattering. The locked forecasts are the fair test.

## Project layout

| Path | What it is |
|---|---|
| `src/parse_wiki.py` | Raw Wikipedia pages to one row per match |
| `src/model.py` | Ratings, set model, match chances |
| `src/forecast.py` | Forecasts a round and freezes it; refuses to overwrite |
| `src/update.py` | Everything needed between rounds, in one command |
| `src/backtest.py`, `src/evaluate.py`, `src/learning.py`, `src/weight_test.py`, `src/challengers.py` | The tests above |
| `src/build_page.py`, `src/share.js` | Page data and the share image |
| `data/processed/matches.csv` | About 6,000 parsed matches with averages |
| `data/forecasts/` | Frozen average-only forecasts, one per round |
| `src/finishing.py`, `data/forecasts_finishing/` | The main model from the last 16 (average + checkout %), its test and its frozen forecasts |
| `data/odds_r3.csv` to `data/odds_r6.csv` | Bookmaker prices, for comparison only |

## Running a round

```bash
pip install -r requirements.txt
python src/update.py
```

That fetches the championship page from Wikipedia, reads new results, locks a forecast for every match whose players are known, and rebuilds the page and the scorecard above. From the last 16 on, `python src/finishing.py lock <round>` then locks the main model's version, once the checkout table is up to date. Neither ever changes a locked forecast. A match that has already started when it is first forecast is marked late and left out of the score.

Each round waits for the one before to finish, with one exception: the last 16 starts on the same evening the last 32 ends, so its known matches are locked just before that session.

## Sources

Match scores and averages, including the page text in `data/raw/wiki/`: Wikipedia, CC BY-SA 4.0. Photos: Wikimedia Commons, credited one by one on the page and in `data/photos/players.json`.

- Bookmaker chances: Paddy Power prices for the last 32, best UK prices listed by [live-darts.com](https://www.live-darts.com/darts-odds/world-championship/) for the last 16 and quarter-finals, and by [Oddschecker](https://www.oddschecker.com/darts/pdc-world-championship) for the semi-finals, taken before each match with the margin removed. For comparison only; the model never uses them.
- Checkout percentages: [Darts Orakel](https://dartsorakel.com). Their table isn't republished here, so `src/finishing.py` needs your own copy.
