# Scoring Algorithm Reference

## Overview

All scores are 0–100 floats. Higher = better opportunity.

---

## 1. Trend Score (weight: 35%)

```python
def trend_score(trend_data: TrendData) -> float:
    direction_bonus = {"rising": 30, "stable": 15, "declining": 0}[trend_data.trend_direction]
    last_month_avg = mean(trend_data.interest_over_time[-30:]) if len(trend_data.interest_over_time) >= 30 else mean(trend_data.interest_over_time)
    recency_score = min(last_month_avg * 0.7, 70)  # normalize to 0–70
    return min(direction_bonus + recency_score, 100)
```

---

## 2. Demand Score (weight: 30%)

```python
import math

def demand_score(listing: EtsyListing) -> float:
    fav_score = min(math.log1p(listing.num_favorers) / math.log1p(1000) * 80, 80)
    view_score = min(math.log1p(listing.views) / math.log1p(10000) * 70, 70)
    return min((fav_score + view_score) / 2 * 100 / 75, 100)
```

---

## 3. Competition Score (weight: 35%)

Higher score = LESS competition = more opportunity.

```python
import statistics

def competition_score(listings: list[EtsyListing]) -> float:
    count_penalty = min(len(listings) * 2, 60)
    prices = [l.price for l in listings if l.price > 0]
    if len(prices) > 1:
        variance_bonus = min(statistics.stdev(prices) / max(prices) * 40, 40)
    else:
        variance_bonus = 0
    return max(0, 100 - count_penalty + variance_bonus)
```

---

## 4. Composite Opportunity Score

```python
def opportunity_score(trend: float, demand: float, competition: float) -> float:
    return round(trend * 0.35 + demand * 0.30 + competition * 0.35, 2)
```

---

## Score Interpretation

| Score | Label | Action |
|---|---|---|
| 70–100 | 🟢 High Opportunity | Enter now |
| 40–69 | 🟡 Moderate | Research further |
| 0–39 | 🔴 Saturated/Declining | Avoid or differentiate heavily |
