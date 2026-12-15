import copy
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
    upstream_branches = r.upstream_shas()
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
    sha = r.upstream_shas()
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


COMMITS = [{"commit": {"committer": {"date": "2026-12-01T00:00:00Z"}}}]


def edited(patch: str) -> dict[str, object]:
    return {"filename": "app/errors.py", "patch": patch, "additions": 1, "changes": 2}


def student_changed(r: Recorded, branch: str, change: dict[str, object]) -> None:
    project = r.student.evidence_project
    default = r.github.recording[f"repos/{project}"]["body"]["default_branch"]
    branches_path = f"repos/{project}/branches?per_page=100"
    branches = copy.deepcopy(r.github.recording[branches_path]["body"])
    moved = "e" * 40
    on_default = next(b for b in branches if b["name"] == default)
    old, on_default["commit"]["sha"] = on_default["commit"]["sha"], moved
    r.github.set(branches_path, 200, branches)
    for path, resp in list(r.github.recording.items()):
        if old in path and "/compare/" not in path:
            r.github.set(
                path.replace(old, moved),
                resp["status"],
                resp["body"],
                resp.get("next_page"),
            )
    upstream = r.github.recording[f"repos/{WILLOW}/branches?per_page=100"]["body"]
    for b in upstream:
        compared = {"ahead_by": 1, "behind_by": 1, "files": [], "commits": COMMITS}
        if b["name"] == branch:
            compared = {**compared, "behind_by": 0, **change}
        r.github.set(
            f"repos/{project}/compare/{b['commit']['sha']}...{moved}?per_page=100",
            200,
            compared,
        )


def test_error_identity_is_not_received_once_the_student_removed_it() -> None:
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    removed = f"-{SENDS_ERRORS[1:]}"
    student_changed(r, branch, {"files": [edited(removed)]})

    reading = r.reader.read(r.student)

    assert reading["C3"].facts_for(PointId("C3.b")) == []
    assert "C3.b" in reading["C3"].nothing_found


def test_error_identity_is_not_received_from_a_file_the_student_renamed() -> None:
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    renamed = {
        **edited(f" {SENDS_ERRORS[1:]}"),
        "filename": "app/failures.py",
        "previous_filename": "app/errors.py",
        "status": "renamed",
    }
    student_changed(r, branch, {"files": [renamed]})

    reading = r.reader.read(r.student)

    assert reading["C3"].facts_for(PointId("C3.b")) == []


def test_error_identity_is_still_received_when_the_student_edited_around_it() -> None:
    branch = Credit("course-2026-fallback-ci")
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    around = f" {SENDS_ERRORS[1:]}\n-logger = None\n+logger = get_logger()"
    student_changed(r, branch, {"files": [edited(around)]})

    reading = r.reader.read(r.student)

    assert reading["C3"].received() == {"C3.b": [branch]}


def edited_notes(count: int) -> list[dict[str, object]]:
    return [{**edited("+note"), "filename": f"notes/{n}.md"} for n in range(count)]


def test_error_identity_is_not_received_when_the_students_compare_lists_300_files() -> (
    None
):
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    student_changed(r, branch, {"files": edited_notes(300)})

    reading = r.reader.read(r.student)

    assert reading["C3"].received() == {}
    assert "C3.b" in reading["C3"].nothing_found


def test_error_identity_is_received_when_the_students_compare_lists_every_file() -> (
    None
):
    branch = Credit("course-2026-fallback-ci")
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    student_changed(r, branch, {"files": edited_notes(299)})

    reading = r.reader.read(r.student)

    assert reading["C3"].received() == {"C3.b": [branch]}


def course_branches_compared_to(
    r: Recorded, head: str, compare: dict[str, object]
) -> None:
    sha = r.upstream_shas()
    for base in (RECORDED_PREFIX, f"{RECORDED_PREFIX}-fallback-clean-bench"):
        r.github.set(
            f"repos/{WILLOW}/compare/{sha[base]}...{head}?per_page=100",
            200,
            {"ahead_by": 1, **compare},
        )


def test_error_identity_added_after_the_students_merge_base_is_not_received() -> None:
    branch = "course-2026-fallback-ci"
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    older = "0" * 40
    student_changed(r, branch, {"behind_by": 1, "merge_base_commit": {"sha": older}})
    course_branches_compared_to(r, older, {"files": []})

    reading = r.reader.read(r.student)

    assert reading["C3"].facts_for(PointId("C3.b")) == []


def test_error_identity_the_branch_deleted_after_the_merge_base_is_received() -> None:
    branch = Credit("course-2026-fallback-ci")
    r = built_on_a_fallback_branch_that_sends_errors(RECORDED_PREFIX, branch)
    sha = r.upstream_shas()
    sends_errors = r.github.recording[
        f"repos/{WILLOW}/compare/{sha[RECORDED_PREFIX]}...{sha[branch]}?per_page=100"
    ]["body"]
    older = "0" * 40
    course_branches_compared_to(r, older, sends_errors)
    course_branches_compared_to(r, sha[branch], {"files": []})
    student_changed(r, branch, {"behind_by": 1, "merge_base_commit": {"sha": older}})

    reading = r.reader.read(r.student)

    assert reading["C3"].received() == {"C3.b": [branch]}
