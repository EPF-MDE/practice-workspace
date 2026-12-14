import shutil
import socket
from pathlib import Path

import pytest
from conftest import MakeClient
from course_folders import on
from courses_under_test import FIXTURES

from app.__main__ import main
from app.settings import ConfigurationError, Settings

VALID = FIXTURES / "courses" / "verify" / "valid"
C1_A = "::: point {#C1.a band=Basic reading=declared-link}"
C1_A_PROOF = "::: proof\nPROOF-C1.a: what shows it.\n:::\n"
C1_B = "::: point {#C1.b band=Solid reading=declared-link}"
C1_C = "::: point {#C1.c band=Outstanding reading=declared-link}"
WILLOW = 'name = "Harbour"\nblock = "harbour"\n'
NO_NETWORK = "verify called the network"


def broken(folder: Path, c1: tuple[str, str] = ("", ""), toml: str = "") -> Path:
    shutil.copytree(VALID, folder)
    old, new = c1
    text = (folder / "c1.md").read_text()
    assert old in text
    (folder / "c1.md").write_text(text.replace(old, new, 1))
    settings = folder / "course.toml"
    settings.write_text(settings.read_text().replace(WILLOW, WILLOW + toml, 1))
    return folder


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def refused(*args: object, **kwargs: object) -> None:
        raise AssertionError(NO_NETWORK)

    monkeypatch.setattr(socket.socket, "connect", refused)
    monkeypatch.setattr(socket, "create_connection", refused)


def verified(folder: Path, capsys: pytest.CaptureFixture[str]) -> tuple[int, str]:
    code = main(["verify", str(folder)])
    return code, capsys.readouterr().out


POINT_CASES = [
    pytest.param(
        (C1_A, C1_A.replace(" reading=declared-link", "")),
        ["point C1.a of C1", "names no reading", "reading=<one of job-present"],
        id="no reading",
    ),
    pytest.param(
        (C1_A, C1_A.replace("declared-link", "telepathy")),
        ["point C1.a of C1", "reading=telepathy is unknown", "declared-link"],
        id="an unknown reading",
    ),
    pytest.param(
        (C1_A, C1_A.replace("}", " job=lint}")),
        ["point C1.a of C1", "takes no parameter 'job'", "no parameter"],
        id="an unknown parameter",
    ),
    pytest.param(
        (C1_A, C1_A.replace("declared-link", "deploy-after-tests deploy=release")),
        ["point C1.a of C1", "deploy-after-tests needs tests=<the test job's name>"],
        id="a missing parameter",
    ),
    pytest.param(
        (C1_A, C1_A.replace("declared-link", 'job-present job=""')),
        ["point C1.a of C1", "job is empty", "the job's name"],
        id="an empty parameter",
    ),
    pytest.param(
        (C1_A, C1_A.replace("declared-link", 'environments environments="|"')),
        ["point C1.a of C1", "environments is empty", "separated by |"],
        id="environments that name none",
    ),
    pytest.param(
        (C1_A_PROOF, ""),
        ["point C1.a of C1", "has no proof", "::: proof"],
        id="no proof",
    ),
    pytest.param(
        (C1_B, C1_B.replace("Solid", "Basic")),
        ["C1 has exactly one Basic point", "not 2 Basic, 0 Solid, 1 Outstanding"],
        id="two Basic points and no Solid one",
    ),
    pytest.param(
        (C1_C, C1_C.replace("Outstanding", "Solid")),
        ["C1 has", "exactly one Outstanding point", "1 Basic, 2 Solid, 0 Outstanding"],
        id="no Outstanding point",
    ),
    pytest.param(
        (C1_B, C1_B.replace("Solid", "Outstanding")),
        ["C1 has", "at least one Solid point", "1 Basic, 0 Solid, 2 Outstanding"],
        id="two Outstanding points",
    ),
]


@pytest.mark.usefixtures("no_network")
@pytest.mark.parametrize(("c1", "expected"), POINT_CASES)
def test_verify_refuses_a_point_or_a_competency_naming_what_is_expected(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    c1: tuple[str, str],
    expected: list[str],
) -> None:
    code, out = verified(broken(tmp_path / "course", c1), capsys)

    problems = [line for line in out.splitlines() if line.startswith("✖")]
    assert code == 1
    assert len(problems) == 1, out
    assert all(part in problems[0] for part in expected), problems[0]


@pytest.mark.parametrize(("c1", "expected"), POINT_CASES)
def test_the_instance_refuses_to_start_on_the_same_point_or_competency(
    tmp_path: Path,
    make_client: MakeClient,
    test_settings: Settings,
    c1: tuple[str, str],
    expected: list[str],
) -> None:
    folder = broken(tmp_path / "course", c1)

    with pytest.raises(ConfigurationError) as refusal:
        make_client(settings=on(test_settings, folder))

    assert all(part in str(refusal.value) for part in expected)


@pytest.mark.usefixtures("no_network")
def test_verify_names_every_problem_of_the_points_at_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = broken(tmp_path / "course", (C1_A_PROOF, ""))
    text = (folder / "c1.md").read_text()
    (folder / "c1.md").write_text(
        text.replace(C1_B, C1_B.replace("declared-link", "merge-rule rule=x")).replace(
            C1_C, C1_C.replace(" reading=declared-link", "")
        )
    )

    code, out = verified(folder, capsys)

    assert code == 1
    for point, problem in (
        ("C1.a", "has no proof"),
        ("C1.b", "takes no parameter 'rule'"),
        ("C1.c", "names no reading"),
    ):
        assert any(point in line and problem in line for line in out.splitlines())


@pytest.mark.usefixtures("no_network")
@pytest.mark.parametrize(
    ("toml", "expected"),
    [
        pytest.param(
            'fallback_branches = ["harbour-2030"]\n',
            "fallback_branches needs course_branch_prefix and upstream",
            id="without a prefix",
        ),
        pytest.param(
            'course_branch_prefix = "harbour-2030"\n'
            'fallback_branches = ["harbour-2030"]\n',
            "fallback_branches needs course_branch_prefix and upstream",
            id="without an upstream",
        ),
        pytest.param(
            'upstream = "fictional-org/harbour"\n'
            'course_branch_prefix = "harbour-2030"\n'
            'fallback_branches = ["harbour-2030", "lighthouse-fallback"]\n',
            "the Fallback Branch 'lighthouse-fallback' does not start with "
            "course_branch_prefix 'harbour-2030'",
            id="a Fallback Branch without the prefix",
        ),
    ],
)
def test_verify_refuses_fallback_branches_it_cannot_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], toml: str, expected: str
) -> None:
    code, out = verified(broken(tmp_path / "course", toml=toml), capsys)

    problems = [line for line in out.splitlines() if line.startswith("✖")]
    assert code == 1
    assert len(problems) == 1, out
    assert "Group 'Harbour'" in problems[0]
    assert expected in problems[0]


@pytest.mark.usefixtures("no_network")
def test_verify_passes_branch_settings_it_can_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    folder = broken(
        tmp_path / "course",
        toml='upstream = "fictional-org/harbour"\n'
        'course_branch_prefix = "harbour-2030"\n'
        'fallback_branches = ["harbour-2030", "harbour-2030-fallback-lamp"]\n',
    )

    code, out = verified(folder, capsys)

    assert code == 0, out
