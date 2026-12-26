# Ad budget greenhouse

> **How soon can you tell which ads work?** For big campaigns, on day one. Moving the budget then added 14.1% to the month.

[![tests](https://github.com/harshpaswanpro/ad-budget-greenhouse/actions/workflows/ci.yml/badge.svg)](https://github.com/harshpaswanpro/ad-budget-greenhouse/actions/workflows/ci.yml)

Which ads waste money, how soon can you tell, and what happens if you move the budget? This project answers that with **16 million real ad views from 675 campaigns**, then checks each answer on days it had not used.

**[Open the live page](https://harshpaswanpro.github.io/ad-budget-greenhouse/)**: a 3D greenhouse where every plant is a real campaign and water is budget.

![A tour of the page](assets/tour.gif)

## What it found

The data is one month of a public ad log from Criteo, an online advertising company: 5.8 million clicks and 209,708 orders.

**1. The same ad pays less each time a person sees it, but gets more clicks.** The first showing earned 5.8 per unit spent. From the 12th on, it earned 1.8. Click rate rose from 34% to 55% over the same range, so a report that only tracks clicks would pick the wrong winner.

![Value by showing](assets/repeats.png)

**2. For big campaigns, waiting costs money.** I moved up to half of each campaign's budget towards the better ones, on different days, and scored the result on the days that followed. For the 100 biggest campaigns, moving on day 1 added 14.1% to the month's value. Waiting until day 15 added 8.2%.

**3. Small campaigns are harder to read early.** On day 1 the numbers captured 82% of the possible gain for big campaigns, but 37% for small ones. By day 5 it was 64% for small ones. The best day for small campaigns looks like day 5, but the gap to day 1 is within the margin of error.

![When to move the budget](assets/timing.png)

**4. A budget plan promises more than it delivers.** Taking 30% from the weakest fifth of campaigns and giving it to the strongest two fifths promised +9.8% value, going by days 1 to 15. On days 16 to 30 it would have delivered **+6.7%**, with a likely range of 4.2 to 10.1. Strong campaigns cool down and weak ones partly recover.

![Before and after](assets/groups.png)

**5. One day is a poor judge of a single campaign.** Of the campaigns that looked weakest after one day, 61% were still below the middle later. After a week it was 83%. A guess scores 50%.

![How early can you judge](assets/early.png)

## The reports it writes

- [**Daily**](reports/daily.csv) and [**weekly**](reports/weekly.csv) reports: spend, clicks, orders, CTR, CPC, CPA, click-to-order rate and ROAS
- [**Campaign tracker**](reports/campaign_tracker.csv): all campaigns with a day 15 action (cut, hold, grow or wait) and what happened next
- [**A/B test plan**](reports/test_plan.md): should we stop after 4 ads per person? It sets the measure, the 56,308 people needed in each group, and what to do with each result

## What you can do on the page

- **Take the tour**, or click any plant to see its numbers
- **Move the water:** pick a day, shift the budget, and see what those campaigns really earned afterwards
- **Close the taps** on repeat ads and see the spend and orders beyond that point
- **Plan a test:** see how many people and days it needs
- **Read and download the reports**

It works with a keyboard, on a phone, and with reduced motion turned on. The 3D is plain WebGL with no libraries.

## What this does not show

- **The prices are disguised.** Criteo changed the cost and order values before publishing, so they are not in any real currency. Ratios can be compared with each other, not with another company's ROAS.
- **"Value" is what the advertiser paid for the order**, not the shop's sales.
- **The budget results are estimates.** They assume extra money earns a campaign's own average. In practice returns usually fall as spend grows.
- **Repeat ads were not tested.** People who see an ad 12 times differ from people who see it once. That is why the project ends in a test plan, not a rule.
- Criteo shows banner ads across websites. Google and Meta campaigns may behave differently.
- "Repeat" counts from the first day of the log. Earlier showings are unknown.

## Run it

```bash
pip install -e ".[dev]"
greenhouse fetch    # downloads the ad log (653 MB) and checks it
greenhouse run      # writes reports/, assets/ and docs/index.html, in under two minutes
pytest              # 39 tests, on a small made-up log
```

Or with Docker: `docker build -t greenhouse . && docker run --rm greenhouse`

| Path | What it holds |
|---|---|
| `config.yml` | Every setting: dates, budget rules, size groups, test size |
| `src/greenhouse/source.py` | Downloads the log, shrinks it and refuses impossible data |
| `src/greenhouse/tables.sql` | Orders, daily results and repeat showings, in DuckDB SQL |
| `src/greenhouse/findings.py` | The five findings and the sample size |
| `src/greenhouse/reports.py` | The reports, tracker and test plan |
| `src/greenhouse/site.py`, `site.html` | The 3D page |

An order counts once, for the last click before it. Day 31 is incomplete and left out. GitHub runs the code checks and tests on Python 3.11 and 3.13 on each push. The page repeats the budget sums in JavaScript. I compared them with Python on 40 game set-ups and 16 test sizes, and they matched.

## Credit

Eustache Diemert, Julien Meynet, Pierre Galland and Damien Lefortier, [*Attribution Modeling Increases Efficiency of Bidding in Display Advertising*](https://arxiv.org/abs/1707.06409), AdKDD & TargetAd 2017. Data: [Criteo Attribution Modeling for Bidding Dataset](https://huggingface.co/datasets/criteo/criteo-attribution-dataset), CC BY-NC-SA 4.0. The log itself is [not stored here](data/README.md). The reports, charts and page data are summaries of it and carry the same licence.

The code is under the MIT License. This is a personal practice project, not connected to Criteo or any advertiser.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.
