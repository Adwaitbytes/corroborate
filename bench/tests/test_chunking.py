from bench.chunking import chunk_study, count_tokens
from bench.dataset import Study


def make_study(words: int) -> Study:
    return Study(
        study_id="42",
        title="A trial",
        date="2010-01-01",
        content=" ".join(f"w{i}" for i in range(words)),
    )


def test_short_study_is_one_chunk() -> None:
    chunks = chunk_study(make_study(50), max_tokens=400, overlap_tokens=50)
    assert len(chunks) == 1
    assert chunks[0].chunk_id == "42:0"
    assert chunks[0].study_title == "A trial"


def test_long_study_is_split_within_budget_with_overlap() -> None:
    chunks = chunk_study(make_study(1000), max_tokens=400, overlap_tokens=50)
    assert len(chunks) > 2
    assert all(chunk.n_tokens <= 400 for chunk in chunks)
    first_tail = chunks[0].text.split()[-50:]
    second_head = chunks[1].text.split()[:50]
    assert first_tail == second_head


def test_chunks_cover_every_word() -> None:
    study = make_study(1000)
    chunks = chunk_study(study, max_tokens=400, overlap_tokens=50)
    covered = {word for chunk in chunks for word in chunk.text.split()}
    assert covered == set(study.content.split())


def test_count_tokens_counts_whitespace_words() -> None:
    assert count_tokens("a b  c\nd") == 4
