import shutil
from pathlib import Path

import pytest
from conftest import MakeClient, sign_in
from course_folders import on
from courses_under_test import (
    FIXTURES,
    TWO_GROUP_FIXTURE,
    OnTheRoster,
    on_the_two_group_fixture,
)

from app.__main__ import main
from app.settings import Settings

VALID = FIXTURES / "courses" / "verify" / "valid"
PROOF = "::: proof\nPROOF-C1.a: what shows it.\n:::\n"
MODEL_ANSWER = (
    "::: model-answer {level=done}\nANCHOR-MODEL: a README, number first.\n:::\n"
)
NEAR_MISSES = "::: near-misses\nANCHOR-NEAR: the number only in passing.\n:::\n"
FOLLOW_UP = "::: follow-up\nANCHOR-FOLLOW: and if the number doubled?\n:::\n"
WORDS = ("ANCHOR", "README", "number", "passing", "doubled", "harbour lamp")
COMPLETE = (MODEL_ANSWER, NEAR_MISSES, FOLLOW_UP)


def course_with_anchor(folder: Path, *parts: str) -> Path:
    shutil.copytree(VALID, folder)
    c1 = folder / "c1.md"
    assert PROOF in c1.read_text()
    anchor = "::: instructor\n" + "\n".join(parts) + ":::\n"
    c1.write_text(c1.read_text().replace(PROOF, f"{PROOF}\n{anchor}", 1))
    return folder


def report(folder: Path, capsys: pytest.CaptureFixture[str]) -> list[str]:
    assert main(["verify", str(folder)]) == 0
    out = capsys.readouterr().out
    assert not any(word in out for word in WORDS), out
    return [line for line in out.splitlines() if line.startswith("⚠")]


def about(lines: list[str], point: str) -> list[str]:
    return [line for line in lines if f"point {point}" in line]


def test_a_complete_banding_anchor_is_not_reported(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = report(course_with_anchor(tmp_path / "course", *COMPLETE), capsys)

    assert about(lines, "C1.a") == []


def test_each_point_with_no_banding_anchor_is_reported_and_verify_succeeds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    lines = report(course_with_anchor(tmp_path / "course", *COMPLETE), capsys)

    for point in ("C1.b", "C1.c"):
        assert about(lines, point) == [f"⚠ c1.md: point {point} has no Banding Anchor"]


@pytest.mark.parametrize(
    ("parts", "lacking"),
    [
        pytest.param(
            (NEAR_MISSES, FOLLOW_UP), "the model answer for level=done", id="model"
        ),
        pytest.param((MODEL_ANSWER, FOLLOW_UP), "the near-misses", id="near-misses"),
        pytest.param((MODEL_ANSWER, NEAR_MISSES), "the follow-up", id="follow-up"),
    ],
)
def test_each_part_a_banding_anchor_lacks_is_named(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    parts: tuple[str, ...],
    lacking: str,
) -> None:
    lines = report(course_with_anchor(tmp_path / "course", *parts), capsys)

    assert about(lines, "C1.a") == [
        f"⚠ c1.md: point C1.a: its Banding Anchor lacks {lacking}"
    ]


def test_a_banding_anchor_with_no_part_lacks_each_of_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = course_with_anchor(tmp_path / "course", "the harbour lamp\n")

    lines = about(report(folder, capsys), "C1.a")

    assert len(lines) == 3
    for part in ("model answer for level=done", "near-misses", "follow-up"):
        assert any(part in line for line in lines)


def test_a_variant_is_optional_and_one_for_a_group_that_does_not_exist_is_named(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    variants = (
        "::: variant {group=Lighthouse}\nthe harbour lamp, lit.\n:::\n",
        "::: variant {group=Quay}\nthe harbour lamp, lit.\n:::\n",
    )
    folder = course_with_anchor(tmp_path / "course", *COMPLETE, *variants)

    lines = about(report(folder, capsys), "C1.a")

    assert lines == [
        "⚠ c1.md: point C1.a: its Banding Anchor has a variant for group=Quay, "
        "which is no Group of the Course"
    ]


def test_a_part_of_a_banding_anchor_outside_an_instructor_block_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = tmp_path / "course"
    shutil.copytree(VALID, folder)
    c1 = folder / "c1.md"
    c1.write_text(c1.read_text().replace(PROOF, PROOF + "\n" + FOLLOW_UP, 1))

    assert main(["verify", str(folder)]) == 1
    out = capsys.readouterr().out
    assert "'::: follow-up' is part of a Banding Anchor" in out
    assert "inside an '::: instructor' block" in out


TWO_GROUP_PROOF = "::: proof\nWHY-PROOF: a note on why the number came first.\n:::\n"


@on_the_two_group_fixture
@pytest.mark.parametrize("parts", [(), COMPLETE], ids=["without", "with"])
def test_the_instance_starts_with_or_without_banding_anchors_and_serves_none(
    tmp_path: Path,
    make_client: MakeClient,
    test_settings: Settings,
    student: OnTheRoster,
    parts: tuple[str, ...],
) -> None:
    folder = shutil.copytree(TWO_GROUP_FIXTURE.folder, tmp_path / "course")
    c1 = folder / "c1.md"
    assert TWO_GROUP_PROOF in c1.read_text()
    anchor = "::: instructor\n" + "\n".join(parts) + ":::\n" if parts else ""
    c1.write_text(c1.read_text().replace(TWO_GROUP_PROOF, TWO_GROUP_PROOF + anchor))
    client = make_client(settings=on(test_settings, folder))
    sign_in(client, student.github_id)

    loaded = repr(client.app.state.course)  # type: ignore[attr-defined]
    served = client.get("/api/competencies/C1")

    assert served.status_code == 200
    assert "WHY-STATEMENT" in served.text
    assert "ANCHOR" not in loaded
    assert "ANCHOR" not in served.text
