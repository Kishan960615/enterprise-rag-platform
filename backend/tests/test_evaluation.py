from app.evaluation import EvaluationResult, expected_rank, summarize, term_coverage


def test_expected_rank_requires_the_document_and_evidence_terms() -> None:
    results: list[dict[str, object]] = [
        {"document_title": "wrong", "text": "Logs are retained for 30 days."},
        {"document_title": "operations", "text": "Logs are retained for 30 days."},
    ]
    assert expected_rank(results, "operations", ["30 days"]) == 2
    assert expected_rank(results, "operations", ["365 days"]) is None


def test_term_coverage_is_case_insensitive() -> None:
    assert term_coverage("Backups run every SIX HOURS.", ["six hours", "quarterly"]) == 0.5


def test_summary_reports_retrieval_generation_and_refusal_metrics() -> None:
    summary = summarize(
        [
            EvaluationResult("one", 1, True, 1.0, None),
            EvaluationResult("two", 2, False, 0.5, None),
            EvaluationResult("unknown", None, None, None, True),
        ]
    )
    assert summary.cases == 3
    assert summary.answerable_cases == 2
    assert summary.hit_at_1 == 0.5
    assert summary.mean_reciprocal_rank == 0.75
    assert summary.citation_accuracy == 0.5
    assert summary.answer_term_coverage == 0.75
    assert summary.refusal_accuracy == 1.0
