# SmartTrip AI Content-Based Recommendation Model

## Status

Phase 2 adds a genuine Scikit-learn content-based recommendation component. It is not a trained supervised model and it does not claim to learn from fabricated data.

The model uses the destination catalog and real persisted user interactions that exist in the database.

## Data Sources

Destination features come from:

- Name
- Country
- Region
- Description
- Interests
- Attraction names

User profiles may come from:

- Recorded `view`, `click`, `save`, `rating`, and `completed_trip` interactions
- The recommendation request interests
- Optional stored `UserPreferences` fields

At present, the system does not fabricate interactions or outcomes.

## Vectorization

The implementation uses `TfidfVectorizer` with:

- Lowercase conversion
- English stop-word removal
- 1–2 word n-grams
- Sublinear term frequency

TF-IDF turns destination feature text into numeric vectors.

## User Profile

For a user with interaction history:

- Viewed destinations receive low weight
- Clicked destinations receive medium weight
- Saved destinations receive higher weight
- Completed trips receive the highest positive implicit weight
- Explicit ratings are normalized to a 0–1 scale

Destination vectors are weighted and combined into a user profile. The profile is normalized before cosine similarity is calculated.

For a user without interaction history:

- Request interests are transformed into a profile
- Travel style is included
- Stored user preferences are used when available
- The existing rule-based engine remains available as a fallback

## Cosine Similarity

Cosine similarity compares the user profile vector with every destination vector:

```text
similarity = cosine(user_profile, destination_profile)
```

Similarity is bounded between 0 and 1 for ranking.

## Hybrid Score

The initial hybrid formula is:

```text
score =
0.55 × content_similarity
+ 0.20 × budget_fit
+ 0.15 × rating_fit
+ 0.10 × season_fit
```

Constraints are calculated from existing project fields:

- Destination estimated cost
- Supplied trip budget
- Destination rating
- Destination `best_time` text
- Supplied `weather` request value

This is a first ranking model, not a learned supervised ranker.

## API Integration

The public endpoint is:

```text
POST /api/recommendations
```

The authenticated endpoint is:

```text
POST /api/recommendations/personalized
```

Both endpoints include a `fallback_used` response field.

If the TF-IDF model cannot be generated or the user profile cannot be created, the API uses the existing rule-based recommendation engine.

## Phase 3 — Ranking Evaluation

### Metrics

`Precision@K` measures relevant destinations in the first K returned IDs:

```text
Precision@K = relevant recommendations in top K / K
```

`Recall@K` measures retrieved relevant destinations:

```text
Recall@K = relevant recommendations in top K / all relevant destinations
```

`F1@K` is the harmonic mean:

```text
F1@K = 2 × Precision@K × Recall@K / (Precision@K + Recall@K)
```

`NDCG@K` rewards relevant destinations appearing earlier in the ranking:

```text
DCG@K = sum((2^grade - 1) / log2(rank + 1))
NDCG@K = DCG@K / ideal_DCG@K
```

Duplicate destination IDs are removed before ranking metrics are calculated.

### Documented Metric Test Data

The metric unit tests use a clear synthetic ranking fixture:

```text
Recommended ranking: [A, B, C, D]
Relevant destinations: {B, D}
K: 3
Top-K ranking: [A, B, C]
```

Expected test values:

- Precision@3: `1/3`
- Recall@3: `1/2`
- F1@3: `0.4`
- NDCG@3: binary relevance at rank 2

These values verify metric implementation only. They are not production model performance results.

### Live API Evaluation

Authenticated endpoint:

```text
GET /api/ml/evaluation/me?k=5
```

The endpoint uses real persisted interactions for the authenticated user:

- Saves are positive
- Completed trips are positive
- Ratings of 4 or 5 are positive

It performs a leave-one-out holdout:

1. Select the latest positive real interaction.
2. Remove that interaction from the profile data.
3. Rank the real current destination catalog.
4. Measure whether the held-out destination appears in the top-K list.

If no positive real interaction exists, the endpoint reports a zero-user evaluation with an explicit data-status message instead of invented performance.

### Performance Interpretation

- A zero-user result means the system had insufficient real positive feedback.
- The implementation does not claim that the current ML engine has proven offline or production quality.
- Meaningful metrics require multiple users and repeated destination interactions.
- Rankings should later be evaluated using time-based train/holdout splits and multiple relevance records.

### Limits

- Current live evaluation is per-user and leave-one-out.
- Single positive interactions provide weak statistical evidence.
- View and click interactions are not treated as positive relevance for live evaluation.
- No collaborative filtering is used.
- No fabricated users, destinations, ratings, or recommendation outcomes are created.

## Limitations

- The recommendation engine currently learns no parameters from historical outcomes.
- The destination catalog may be too small to demonstrate meaningful personalization.
- Cosine similarity is based only on available text metadata.
- Budget and season constraints are estimates rather than live pricing or weather data.
- Recommendation effectiveness cannot be conclusively measured until meaningful real interaction data exists.
- Viewing and saving interactions are implicit signals and may not represent true preference.
- The `weather` field is a lightweight text constraint, not a live weather integration.
- Existing historical interactions may be sparse and can provide weak personalization.
- Collaborative filtering is deliberately excluded until sufficient real user-destination interaction data exists.

## Failure and Fallback Behavior

Safe fallback occurs for:

- Missing destination catalog
- Empty destination text fields
- Empty or unavailable TF-IDF matrix
- Missing user profile text
- Vector or similarity exceptions

No fabricated interaction rows are created by this code.
