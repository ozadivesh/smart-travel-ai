"""Offline and live ranking evaluation utilities for SmartTrip AI."""

import math
from typing import Iterable, Mapping, Sequence


def _normalized_recommendations(recommended_ids: Iterable) -> list:
    """Remove duplicate IDs while preserving recommendation rank order."""
    normalized = []
    seen = set()
    for destination_id in recommended_ids:
        if destination_id not in seen:
            normalized.append(destination_id)
            seen.add(destination_id)
    return normalized


def precision_at_k(recommended_ids: Iterable, relevant_ids: Iterable, k: int) -> float:
    if k <= 0:
        return 0.0
    recommended = _normalized_recommendations(recommended_ids)[:k]
    relevant = set(relevant_ids)
    if not recommended:
        return 0.0
    return sum(destination_id in relevant for destination_id in recommended) / k


def recall_at_k(recommended_ids: Iterable, relevant_ids: Iterable, k: int) -> float:
    if k <= 0:
        return 0.0
    recommended = set(_normalized_recommendations(recommended_ids)[:k])
    relevant = set(relevant_ids)
    if not relevant:
        return 0.0
    return len(recommended.intersection(relevant)) / len(relevant)


def f1_at_k(recommended_ids: Iterable, relevant_ids: Iterable, k: int) -> float:
    precision = precision_at_k(recommended_ids, relevant_ids, k)
    recall = recall_at_k(recommended_ids, relevant_ids, k)
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def ndcg_at_k(
    recommended_ids: Iterable,
    relevance_grades: Mapping,
    k: int,
) -> float:
    """Calculate graded or binary NDCG@K. Missing destination grades are zero."""
    if k <= 0:
        return 0.0

    recommended = _normalized_recommendations(recommended_ids)[:k]
    grades = {
        destination_id: max(0.0, float(grade))
        for destination_id, grade in relevance_grades.items()
    }

    dcg = 0.0
    for rank, destination_id in enumerate(recommended, start=1):
        grade = grades.get(destination_id, 0.0)
        dcg += (2 ** grade - 1) / math.log2(rank + 1)

    ideal_grades = sorted(grades.values(), reverse=True)[:k]
    idcg = sum(
        (2 ** grade - 1) / math.log2(rank + 1)
        for rank, grade in enumerate(ideal_grades, start=1)
    )

    if idcg == 0:
        return 0.0
    return dcg / idcg


def evaluate_ranking(
    recommended_ids: Iterable,
    relevant_ids: Iterable,
    k: int,
    relevance_grades: Mapping | None = None,
) -> dict:
    """Return Precision, Recall, F1 and NDCG for one ranked recommendation list."""
    relevant = set(relevant_ids)
    grades = dict(relevance_grades or {})
    if not grades:
        grades = {destination_id: 1.0 for destination_id in relevant}

    return {
        "k": k,
        "precision": round(precision_at_k(recommended_ids, relevant, k), 6),
        "recall": round(recall_at_k(recommended_ids, relevant, k), 6),
        "f1": round(f1_at_k(recommended_ids, relevant, k), 6),
        "ndcg": round(ndcg_at_k(recommended_ids, grades, k), 6),
    }


def aggregate_ranking_evaluation(evaluations: Sequence[dict]) -> dict:
    """Macro-average completed user/ranking evaluations."""
    if not evaluations:
        return {
            "users_evaluated": 0,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "ndcg": 0.0,
        }

    count = len(evaluations)
    return {
        "users_evaluated": count,
        "precision": round(sum(item["precision"] for item in evaluations) / count, 6),
        "recall": round(sum(item["recall"] for item in evaluations) / count, 6),
        "f1": round(sum(item["f1"] for item in evaluations) / count, 6),
        "ndcg": round(sum(item["ndcg"] for item in evaluations) / count, 6),
    }
