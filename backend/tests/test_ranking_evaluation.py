import math

from app.ai.evaluation import (
    aggregate_ranking_evaluation,
    evaluate_ranking,
    f1_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
)


# DOCUMENTED TEST DATA
# Catalog ranking: [A, B, C, D]
# Relevant destinations: {B, D}
# K = 3
# Thus the top three contain B but not D.
def test_precision_at_k_documented_fixture():
    assert precision_at_k(["A", "B", "C"], {"B", "D"}, 3) == 1 / 3


def test_recall_at_k_documented_fixture():
    assert recall_at_k(["A", "B", "C"], {"B", "D"}, 3) == 1 / 2


def test_f1_at_k_documented_fixture():
    # Precision 1/3 and recall 1/2 produce F1 2/5.
    assert math.isclose(f1_at_k(["A", "B", "C"], {"B", "D"}, 3), 0.4)


def test_ndcg_at_k_documented_fixture():
    # B is relevant at rank 2 and D is absent from the top three.
    result = ndcg_at_k(["A", "B", "C"], {"B": 1.0, "D": 1.0}, 3)
    assert math.isclose(result, (1 / math.log2(3)) / (1 + 1 / math.log2(3)))


def test_evaluate_ranking_and_duplicate_ids():
    result = evaluate_ranking(["A", "B", "B", "D"], {"B", "D"}, 3)

    assert result["k"] == 3
    assert result["precision"] == round(2 / 3, 6)
    assert result["recall"] == 1.0
    assert result["f1"] == 0.8
    assert 0 <= result["ndcg"] <= 1


def test_zero_relevant_and_zero_k_cases():
    assert precision_at_k(["A", "B"], set(), 2) == 0
    assert recall_at_k(["A", "B"], set(), 2) == 0
    assert f1_at_k(["A", "B"], set(), 2) == 0
    assert ndcg_at_k(["A", "B"], {}, 2) == 0
    assert precision_at_k(["A"], {"A"}, 0) == 0


def test_aggregate_ranking_evaluation_macro_average():
    evaluations = [
        {"precision": 0.5, "recall": 0.25, "f1": 0.333333, "ndcg": 0.4},
        {"precision": 1.0, "recall": 0.5, "f1": 0.666667, "ndcg": 0.8},
    ]

    result = aggregate_ranking_evaluation(evaluations)

    assert result["users_evaluated"] == 2
    assert result["precision"] == 0.75
    assert result["recall"] == 0.375
    assert result["f1"] == 0.5
    assert result["ndcg"] == 0.6


def test_aggregate_no_evaluation_data():
    assert aggregate_ranking_evaluation([])["users_evaluated"] == 0
