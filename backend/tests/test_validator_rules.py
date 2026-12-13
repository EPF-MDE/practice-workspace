import json
from collections.abc import Callable
from pathlib import Path

import pytest
from courses_under_test import DEMO_COURSE
from validator_helpers import (
    ANCHORS,
    RECORDS,
    ROSTER,
    VALID_SETS,
    QuestionSet,
    broken,
    checked,
    questions,
    the,
    valid_set,
)

from app.evidence_reading import EvidenceRecord, FactsMissing, RecordFiles
from app.settings import Settings
from app.validator import CannotBeBuilt, check, main


def _without_a_written_follow_up(s: QuestionSet) -> None:
    q = the(s, "C1.a", "show")
    del q["follow_up"], q["follow_up_link"]


def test_a_show_question_without_a_link_is_valid_when_the_set_says_so() -> None:
    def says_so(s: QuestionSet) -> None:
        _without_a_written_follow_up(s)
        s["without_a_link"] = ["C1.a"]

    assert checked("margaret-willow", broken("margaret-willow", says_so)).passes
    silent = checked(
        "margaret-willow", broken("margaret-willow", _without_a_written_follow_up)
    )
    assert len(silent.replaced) == 1
    assert the(silent.question_set, "C1.a")["follow_up_fallback"]


def test_a_show_question_without_a_link_still_needs_its_fallback_wording() -> None:
    def says_so_but_has_none(s: QuestionSet) -> None:
        _without_a_written_follow_up(s)
        del the(s, "C1.a", "show")["follow_up_fallback"]
        s["without_a_link"] = ["C1.a"]

    result = checked("margaret-willow", broken("margaret-willow", says_so_but_has_none))

    assert len(result.replaced) == 1


def _drop_the_third_question_of_c2(s: QuestionSet) -> None:
    s["questions"].remove(the(s, "C2.c"))


def test_a_third_question_may_be_absent_only_when_the_set_says_it_is_settled() -> None:
    def settled(s: QuestionSet) -> None:
        _drop_the_third_question_of_c2(s)
        s["settled"] = ["C2.c"]

    assert checked("margaret-willow", broken("margaret-willow", settled)).passes
    unsaid = checked(
        "margaret-willow", broken("margaret-willow", _drop_the_third_question_of_c2)
    )
    assert [r.number for r in unsaid.replaced] == [None]
    assert len(questions(unsaid.question_set, "C2")) == 3


def test_a_wording_that_names_a_level_or_a_band_passes() -> None:
    def name_them(s: QuestionSet) -> None:
        the(s, "C1.a", "show")["wording"] += (
            " I have done it. At Outstanding, say what you would change. Not yet."
        )

    assert checked("margaret-willow", broken("margaret-willow", name_them)).passes


def test_a_set_that_cannot_be_built_says_why() -> None:
    with pytest.raises(CannotBeBuilt, match="no Evidence reading record"):
        checked("ada-willow", valid_set("margaret-willow"))
    with pytest.raises(CannotBeBuilt, match="no list of questions"):
        checked("margaret-willow", {"questions": "none"})


def test_a_set_whose_record_lost_its_facts_cannot_be_built() -> None:
    record = RecordFiles(RECORDS).record("margaret-willow")
    assert isinstance(record, EvidenceRecord)
    lost = FactsMissing(
        login="margaret-willow", standing=record.standing, readings=["reading-1"]
    )

    with pytest.raises(CannotBeBuilt, match="facts are lost"):
        check(
            valid_set("margaret-willow"),
            ROSTER["margaret-willow"],
            lost,
            DEMO_COURSE.course,
            ANCHORS,
        )


def _settings() -> Settings:
    return Settings(
        _env_file=None,
        course_folder=str(DEMO_COURSE.folder),
        roster_file=str(DEMO_COURSE.roster_file),
    )


def test_the_command_writes_each_set_that_passes_and_reports_each_replacement(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sets, out = tmp_path / "sets", tmp_path / "out"
    sets.mkdir()
    for login in ("katherine-cedar", "margaret-willow"):
        (sets / f"{login}.json").write_text((VALID_SETS / f"{login}.json").read_text())
    broken_one = valid_set("katherine-cedar")
    broken_one["questions"][0]["wording"] = "Something else."
    (sets / "katherine-cedar.json").write_text(json.dumps(broken_one))

    code = main([str(sets), "--records", str(RECORDS), "--out", str(out)], _settings())

    assert code == 0
    report = capsys.readouterr().out
    assert "katherine-cedar: 1 replaced" in report
    assert "margaret-willow: 0 replaced" in report
    written = json.loads((out / "katherine-cedar.json").read_text())
    assert checked("katherine-cedar", written).passes


def test_the_command_reports_each_student_whose_set_cannot_be_built(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    sets, out = tmp_path / "sets", tmp_path / "out"
    sets.mkdir()
    (sets / "ada-willow.json").write_text(
        (VALID_SETS / "margaret-willow.json").read_text()
    )
    (sets / "nobody.json").write_text("{}")

    code = main([str(sets), "--records", str(RECORDS), "--out", str(out)], _settings())

    assert code == 1
    report = capsys.readouterr().out
    assert "ada-willow: FAILED, there is no Evidence reading record" in report
    assert "nobody: FAILED, nobody is not on the Roster" in report
    assert not (out / "ada-willow.json").exists()


def test_a_show_question_without_a_link_carries_its_fallback_wording_only() -> None:
    def says_so_but_keeps_its_written_follow_up(s: QuestionSet) -> None:
        s["without_a_link"] = ["C1.a"]

    result = checked(
        "margaret-willow",
        broken("margaret-willow", says_so_but_keeps_its_written_follow_up),
    )

    assert len(result.replaced) == 1
    show = the(result.question_set, "C1.a", "show")
    assert "follow_up" not in show and "follow_up_link" not in show
    assert show["follow_up_fallback"]


def _expect(sentence: str) -> Callable[[QuestionSet], None]:
    def change(s: QuestionSet) -> None:
        q = the(s, "C1.a", "show")
        q["expectation"]["done"] = sentence
        q["wording"] += " Look at the eyes."

    return change


def test_a_sentence_of_the_expectation_leaks_only_as_whole_words() -> None:
    assert checked("margaret-willow", broken("margaret-willow", _expect("Eye."))).passes
    leaking = checked("margaret-willow", broken("margaret-willow", _expect("Eyes.")))
    assert len(leaking.replaced) == 1
