from dataclasses import dataclass


@dataclass(frozen=True)
class EvaluationResult:
    case_id: str
    rank: int | None
    citation_correct: bool | None
    answer_term_coverage: float | None
    refusal_correct: bool | None


@dataclass(frozen=True)
class EvaluationSummary:
    cases: int
    answerable_cases: int
    hit_at_1: float
    mean_reciprocal_rank: float
    citation_accuracy: float
    answer_term_coverage: float
    refusal_accuracy: float


def expected_rank(
    results: list[dict[str, object]],
    expected_document: str,
    expected_terms: list[str],
) -> int | None:
    """Return the one-based rank of the first result containing the expected evidence."""
    normalized_terms = [term.casefold() for term in expected_terms]
    for rank, result in enumerate(results, start=1):
        text = str(result.get("text", "")).casefold()
        title = str(result.get("document_title", ""))
        if title == expected_document and all(term in text for term in normalized_terms):
            return rank
    return None


def term_coverage(text: str, expected_terms: list[str]) -> float:
    if not expected_terms:
        return 1.0
    normalized = text.casefold()
    return sum(term.casefold() in normalized for term in expected_terms) / len(expected_terms)


def summarize(results: list[EvaluationResult]) -> EvaluationSummary:
    answerable = [
        result
        for result in results
        if result.rank is not None or result.refusal_correct is None
    ]
    refusals = [result for result in results if result.refusal_correct is not None]
    ranks = [result.rank for result in answerable]
    citations = [
        result.citation_correct
        for result in answerable
        if result.citation_correct is not None
    ]
    coverage = [
        result.answer_term_coverage
        for result in answerable
        if result.answer_term_coverage is not None
    ]
    return EvaluationSummary(
        cases=len(results),
        answerable_cases=len(answerable),
        hit_at_1=sum(rank == 1 for rank in ranks) / len(answerable) if answerable else 0.0,
        mean_reciprocal_rank=(
            sum(1 / rank if rank else 0.0 for rank in ranks) / len(answerable)
            if answerable
            else 0.0
        ),
        citation_accuracy=sum(bool(item) for item in citations) / len(citations)
        if citations
        else 0.0,
        answer_term_coverage=sum(coverage) / len(coverage) if coverage else 0.0,
        refusal_accuracy=sum(bool(result.refusal_correct) for result in refusals) / len(refusals)
        if refusals
        else 0.0,
    )
