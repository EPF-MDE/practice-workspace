import json
import time
from pathlib import Path

import pytest
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import (
    ADA,
    INSTRUCTOR,
    fixture_set,
    pass_the_rules_and_the_sample,
    screen,
)
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings

ADA_LOGIN = "ada-willow"
MORE_THAN_A_MINUTE_OF_GITHUB_WRITES = 40
NOT_KEPT_WAITING_FOR_GITHUB_S = 30


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def copies_of_ada(into: Path, count: int) -> tuple[Path, list[int]]:
    sets = into / "question-sets"
    sets.mkdir()
    rows = ["github_login,github_id,name,group,evidence_project"]
    ids = []
    for copy in range(count):
        login, github_id = f"{ADA_LOGIN}-{copy}", ADA * 1000 + copy
        rows.append(f"{login},{github_id},Ada Lovelace,Willow,{login}/lendly")
        (sets / f"{login}.json").write_text(json.dumps(fixture_set(ADA_LOGIN)))
        ids.append(github_id)
    roster = into / "roster.csv"
    roster.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return roster, ids


def test_an_instance_on_fake_readings_holds_every_question_set_without_waiting(
    test_settings: Settings, tmp_path: Path
) -> None:
    roster, ids = copies_of_ada(tmp_path, MORE_THAN_A_MINUTE_OF_GITHUB_WRITES)
    started = time.monotonic()

    app = create_app(
        settings=test_settings.model_copy(
            update={
                "instructor_github_id": INSTRUCTOR,
                "store": "memory",
                "repository_reading": "fake",
                "repository_readings_dir": str(tmp_path),
                "roster_file": str(roster),
            }
        )
    )

    assert time.monotonic() - started < NOT_KEPT_WAITING_FOR_GITHUB_S
    instructor = TestClient(app)
    instructor.get("/auth/login", params={"github_id": INSTRUCTOR})
    assert instructor.post("/api/instructor/groups/Willow/open").status_code == 200
    last = TestClient(app)
    last.get("/auth/login", params={"github_id": ids[-1]})
    pass_the_rules_and_the_sample(last)
    assert screen(last)["question"]["number"] == 1
