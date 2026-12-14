import json

from app.course import CourseBranches
from app.repository_reading import (
    STUDENT,
    InMemoryReadings,
    RepositoryReader,
    RepositoryReading,
)
from app.repository_reading.recorded import RecordedGitHub, load_recording

from .conftest import COURSE_BRANCHES, FIXTURES, REPOSITORIES, WILLOW, Recorded

RECORDED_PREFIX = "course-2026"
OTHER_PREFIX = "harbour-2030"


def renamed(name: str) -> RecordedGitHub:
    text = json.dumps(load_recording(FIXTURES / f"{name}.json.gz"))
    return RecordedGitHub(json.loads(text.replace(RECORDED_PREFIX, OTHER_PREFIX)))


def facts(reading: RepositoryReading) -> list[tuple[str, str, str]]:
    return sorted(
        (f.point, f.credited_to, f.text)
        for c in reading.competencies.values()
        for f in c.facts
    )


def test_a_course_whose_branches_have_other_names_is_read_the_same_way() -> None:
    original = Recorded("work-off-default")
    expected = [
        tuple(part.replace(RECORDED_PREFIX, OTHER_PREFIX) for part in fact)
        for fact in facts(original.reader.read(original.student))
    ]
    other_branches = CourseBranches(
        OTHER_PREFIX,
        tuple(
            name.replace(RECORDED_PREFIX, OTHER_PREFIX)
            for name in COURSE_BRANCHES.fallbacks
        ),
    )
    student = original.student
    student = type(student)(
        student.login,
        student.group,
        student.evidence_project,
        student.upstream,
        other_branches,
    )

    reading = RepositoryReader(renamed("work-off-default"), InMemoryReadings()).read(
        student
    )

    assert facts(reading) == expected
    assert any(f[1] == f"{OTHER_PREFIX}-fallback-ci" for f in facts(reading))


def test_without_the_settings_only_the_upstreams_default_branch_is_compared() -> None:
    r = Recorded("deleted-pr-branch")
    r.github.set(f"repos/{WILLOW}", 200, {"default_branch": RECORDED_PREFIX})
    upstream_branches = {
        b["name"]: b["commit"]["sha"]
        for b in r.github.recording[f"repos/{WILLOW}/branches?per_page=100"]["body"]
    }
    student = REPOSITORIES["deleted-pr-branch"]
    student = type(student)(
        student.login, student.group, student.evidence_project, student.upstream
    )

    reading = r.reader.read(student)

    compared_with = {
        p.split("/compare/")[1].split("...")[0]
        for p in r.github.requests
        if f"repos/{student.evidence_project}/compare/" in p
    }
    assert compared_with == {upstream_branches[RECORDED_PREFIX]}
    assert not reading.empty
    assert {f.detail["closest"] for f in reading["C1"].facts} == {RECORDED_PREFIX}
    assert all(f.credited_to in (STUDENT, RECORDED_PREFIX) for f in reading["C2"].facts)
