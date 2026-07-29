from app.config import Settings
from app.rag import (
    Embeddings,
    chunk_blocks,
    reciprocal_rank_fusion,
    select_relevant_excerpt,
)


def test_chunking_is_bounded_and_overlapping() -> None:
    text = " ".join(f"word{index}" for index in range(30))
    chunks = chunk_blocks([(text, {"page": 1})], target_words=12, overlap_words=3)
    assert len(chunks) == 3
    assert all(len(chunk.split()) <= 12 for chunk, _ in chunks)
    assert chunks[0][0].split()[-3:] == chunks[1][0].split()[:3]


async def test_deterministic_embeddings_are_stable_and_normalized() -> None:
    settings = Settings(secret_key="x" * 32, embedding_dimensions=32)
    provider = Embeddings(settings)
    first, second = await provider.embed(["retention policy", "retention policy"])
    assert first == second
    assert round(sum(value * value for value in first), 6) == 1.0


def test_relevant_excerpt_prefers_sentences_matching_the_question() -> None:
    text = (
        "# Handbook Production logs are retained for 30 days. "
        "Backups run every six hours. Security events are retained for 365 days."
    )
    excerpt = select_relevant_excerpt("How long are production logs retained?", text)
    assert excerpt.startswith("Handbook Production logs are retained for 30 days.")
    assert "Backups run" not in excerpt


def test_reciprocal_rank_fusion_rewards_results_present_in_both_lists() -> None:
    scores = reciprocal_rank_fusion([["semantic-only", "both"], ["both", "keyword-only"]])
    assert scores["both"] > scores["semantic-only"]
    assert scores["both"] > scores["keyword-only"]
