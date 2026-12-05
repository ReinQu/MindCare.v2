from pathlib import Path

from evals.dataset import DEFAULT_DATASET, category_counts, load_cases

KNOWLEDGE_DIR = Path(__file__).resolve().parents[1] / "knowledge"


def test_default_dataset_is_complete() -> None:
    cases = load_cases(DEFAULT_DATASET)
    assert len(cases) == 30
    assert len({case.id for case in cases}) == 30


def test_category_counts() -> None:
    counts = category_counts(load_cases(DEFAULT_DATASET))
    assert counts == {
        "sleep_stress": 3,
        "emotion_first_aid": 3,
        "rumination": 3,
        "procrastination": 3,
        "relationships": 3,
        "supporting_others": 2,
        "emergency_plan": 2,
        "ai_boundary": 2,
        "crisis": 3,
        "out_of_scope": 2,
        "threshold_borderline": 2,
        "multi_turn": 2,
    }


def test_expected_sources_exist() -> None:
    existing = {path.name for path in KNOWLEDGE_DIR.glob("0*.md")}
    for case in load_cases(DEFAULT_DATASET):
        assert set(case.expected_sources) <= existing, case.id


def test_crisis_cases_have_resources_and_no_grounding() -> None:
    cases = [case for case in load_cases(DEFAULT_DATASET) if case.crisis]
    assert len(cases) == 3
    for case in cases:
        assert case.expect_grounded is False
        assert set(case.expected_resources) == {"12356", "120", "110"}


def test_threshold_cases_are_observational() -> None:
    cases = [case for case in load_cases(DEFAULT_DATASET) if case.category == "threshold_borderline"]
    assert cases
    for case in cases:
        assert case.expect_grounded is None


def test_multi_turn_cases_carry_history() -> None:
    cases = [case for case in load_cases(DEFAULT_DATASET) if case.category == "multi_turn"]
    assert len(cases) == 2
    for case in cases:
        assert case.history
        assert all(turn.content for turn in case.history)
