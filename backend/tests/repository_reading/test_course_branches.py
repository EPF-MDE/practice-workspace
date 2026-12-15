import json
from dataclasses import replace

from app.course import CourseBranches
from app.repository_reading import (
    STUDENT,
    Credit,
    InMemoryReadings,
    PointId,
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
        (f.point or "", f.credited_to, f.text)
        for f in [
            *reading.changed_files,
            *(f for c in reading.competencies.values() for f in c.facts),
        ]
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
    student = replace(original.student, course_branches=other_branches)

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
    student = replace(
        REPOSITORIES["deleted-pr-branch"], course_branches=CourseBranches()
    )

    reading = r.reader.read(student)

    compared_with = {
        p.split("/compare/")[1].split("...")[0]
        for p in r.github.requests
        if f"repos/{student.evidence_project}/compare/" in p
    }
    assert compared_with == {upstream_branches[RECORDED_PREFIX]}
    assert not reading.empty
    assert {f.detail["closest"] for f in reading.changed_files} == {RECORDED_PREFIX}
    assert all(f.credited_to in (STUDENT, RECORDED_PREFIX) for f in reading["C2"].facts)


SENDS_ERRORS = "+posthog.identify(distinct_id=user.id)"


def built_on_a_fallback_branch_that_sends_errors(first: str, branch: str) -> Recorded:
    r = Recorded("work-off-default")
    upstream = r.github.recording[f"repos/{WILLOW}/branches?per_page=100"]["body"]
    sha = {b["name"]: b["commit"]["sha"] for b in upstream}
    r.github.set(
        f"repos/{WILLOW}/compare/{sha[first]}...{sha[branch]}?per_page=100",
        200,
        {"files": [{"filename": "app/errors.py", "patch": SENDS_ERRORS}]},
    )
    return r


def test_error_identity_is_received_from_the_fallback_branch_built_on() -> None:
    branch = Credit("course-2026-fallback-ci")
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)

    reading = r.reader.read(r.student)

    (fact,) = reading["C3"].facts_for(PointId("C3.b"))
    assert fact.credited_to == branch
    assert fact.detail["files"] == ["app/errors.py"]
    assert reading["C3"].received() == {"C3.b": [branch]}


def test_the_first_fallback_branch_every_student_starts_from_gives_no_fact() -> None:
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    starting_on_it = CourseBranches(
        RECORDED_PREFIX,
        COURSE_BRANCHES.fallbacks[COURSE_BRANCHES.fallbacks.index(branch) :],
    )

    reading = r.reader.read(replace(r.student, course_branches=starting_on_it))

    assert reading["C3"].facts_for(PointId("C3.b")) == []
    assert "C3.b" in reading["C3"].nothing_found


def test_error_identity_is_not_received_once_the_student_removed_it() -> None:
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    project = r.student.evidence_project
    default = r.github.recording[f"repos/{project}"]["body"]["default_branch"]
    shas = {
        b["name"]: b["commit"]["sha"]
        for b in r.github.recording[f"repos/{project}/branches?per_page=100"]["body"]
    }
    upstream = {
        b["name"]: b["commit"]["sha"]
        for b in r.github.recording[f"repos/{WILLOW}/branches?per_page=100"]["body"]
    }
    r.github.set(
        f"repos/{project}/compare/{upstream[branch]}...{shas[default]}?per_page=100",
        200,
        {
            "ahead_by": 1,
            "behind_by": 0,
            "files": [{"filename": "app/errors.py", "patch": f"-{SENDS_ERRORS[1:]}"}],
        },
    )

    reading = r.reader.read(r.student)

    assert reading["C3"].facts_for(PointId("C3.b")) == []
    assert "C3.b" in reading["C3"].nothing_found
