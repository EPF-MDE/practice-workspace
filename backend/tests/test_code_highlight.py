from pathlib import Path

import pytest
from conftest import MakeClient, sign_in
from course_folders import on, with_every_competency, write_course_folder
from courses_under_test import TWO_GROUP_FIXTURE, CourseFolder
from fastapi.testclient import TestClient

from app.settings import Settings


@pytest.fixture
def course() -> CourseFolder:
    return TWO_GROUP_FIXTURE


def fenced(language: str) -> str:
    return (
        "## Read {#read minutes=5}\n\n"
        f"```{language}\n\ndef total(n):\n    return n < 2  # small\n```\n"
    )


def step_html(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path, language: str
) -> str:
    folder = write_course_folder(tmp_path, with_every_competency(C1=fenced(language)))
    client: TestClient = make_client(settings=on(test_settings, folder))
    sign_in(client, TWO_GROUP_FIXTURE.student.github_id)
    step = client.get("/api/competencies/C1").json()["steps"][0]
    return "".join(b.get("html", "") for b in step["blocks"])


def test_a_fence_in_a_known_language_comes_with_its_tokens_marked(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path
) -> None:
    html = step_html(make_client, test_settings, tmp_path, "python")

    assert html.startswith('<pre><code class="language-python">\n<span')
    assert '<span class="k">def</span>' in html
    assert '<span class="nf">total</span>' in html
    assert '<span class="c1"># small</span>' in html
    assert "&lt;" in html


@pytest.mark.parametrize("language", ["", "text", "no-such-language"])
def test_a_fence_in_no_known_language_stays_plain_escaped_text(
    make_client: MakeClient, test_settings: Settings, tmp_path: Path, language: str
) -> None:
    html = step_html(make_client, test_settings, tmp_path, language)

    assert "<span" not in html
    assert "\ndef total(n):\n    return n &lt; 2  # small\n</code></pre>" in html
