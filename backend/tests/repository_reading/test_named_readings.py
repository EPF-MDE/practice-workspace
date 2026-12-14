import json
import re
from dataclasses import replace

from app.content import NamedReading, ReadingName
from app.course import CourseBranches
from app.repository_reading import (
    InMemoryReadings,
    PointId,
    PointsToRead,
    RepositoryReader,
    RepositoryReading,
)
from app.repository_reading.recorded import RecordedGitHub, load_recording

from .conftest import COURSE_BRANCHES, FIXTURES, REPOSITORIES

RECORDED_PREFIX = "course-2026"
OTHER_PREFIX = "harbour-2030"
OTHER_BRANCHES = CourseBranches(
    OTHER_PREFIX,
    tuple(n.replace(RECORDED_PREFIX, OTHER_PREFIX) for n in COURSE_BRANCHES.fallbacks),
)
RENAMED = {
    RECORDED_PREFIX: OTHER_PREFIX,
    '"production"': '"live"',
    '"staging"': '"qa"',
    '"branch-26"': '"fix/branch-26"',
}
DECLARED_LINK = NamedReading(ReadingName.DECLARED_LINK)


def points(**readings: NamedReading) -> PointsToRead:
    by_competency: dict[str, dict[str, NamedReading]] = {"C1": {}, "C2": {}, "C3": {}}
    for id, reading in readings.items():
        competency, letter = id.split("_")
        by_competency[competency][f"{competency}.{letter}"] = reading
    return by_competency


def read(
    recording: str, course: PointsToRead, renamed: dict[str, str] | None = None
) -> tuple[RepositoryReading, list[str]]:
    text = json.dumps(load_recording(FIXTURES / f"{recording}.json.gz"))
    for recorded, other in (RENAMED | (renamed or {})).items():
        text = text.replace(recorded, other)
    text = re.sub("posthog", "lanternlog", text, flags=re.IGNORECASE)
    github = RecordedGitHub(json.loads(text))
    student = replace(
        REPOSITORIES[recording], course_branches=OTHER_BRANCHES, points=course
    )
    reading = RepositoryReader(github, InMemoryReadings()).read(student)
    return reading, github.requests


def test_job_present_finds_the_named_job_on_the_default_branch() -> None:
    job = NamedReading(ReadingName.JOB_PRESENT, {"job": "architecture"})
    absent = NamedReading(ReadingName.JOB_PRESENT, {"job": "lint"})

    reading, _ = read("deleted-pr-branch", points(C2_k=job, C2_m=absent))

    (fact,) = reading["C2"].facts_for(PointId("C2.k"))
    assert fact.detail["workflow"].startswith(".github/workflows/")
    assert fact.credited_to == "student"
    assert reading["C2"].nothing_found == ["C2.m"]


def test_red_then_green_finds_the_pull_request_whose_check_went_red_then_green() -> (
    None
):
    course = points(C2_k=NamedReading(ReadingName.RED_THEN_GREEN))

    reading, _ = read("deleted-pr-branch", course)

    facts = reading["C2"].facts_for(PointId("C2.k"))
    assert [f.detail["pull_request"] for f in facts] == [2]


def test_merge_rule_finds_the_rules_on_the_default_branch() -> None:
    reading, _ = read(
        "deleted-pr-branch", points(C2_k=NamedReading(ReadingName.MERGE_RULE))
    )

    (fact,) = reading["C2"].facts_for(PointId("C2.k"))
    assert fact.detail["required_checks"] == ["architecture", "test"]


def test_deploy_after_tests_finds_what_the_named_deploy_job_waits_for() -> None:
    deploy = {"deploy": "deploy", "tests": "test"}
    release = {"deploy": "release", "tests": "test"}

    reading, _ = read(
        "both-environments",
        points(
            C2_k=NamedReading(ReadingName.DEPLOY_AFTER_TESTS, deploy),
            C2_m=NamedReading(ReadingName.DEPLOY_AFTER_TESTS, release),
        ),
    )

    waits = [
        f.detail
        for f in reading["C2"].facts_for(PointId("C2.k"))
        if "needs" in f.detail
    ]
    assert [(d["job"], d["waits_for_test"]) for d in waits] == [
        ("deploy-staging", True)
    ]
    assert all(
        "needs" not in f.detail for f in reading["C2"].facts_for(PointId("C2.m"))
    )


def test_environments_finds_the_last_deployment_to_each_named_environment() -> None:
    environments = {"environments": "qa|live"}
    one = {"environments": "live"}

    reading, _ = read(
        "both-environments",
        points(
            C2_k=NamedReading(ReadingName.ENVIRONMENTS, environments),
            C2_m=NamedReading(ReadingName.ENVIRONMENTS, one),
            C2_n=NamedReading(ReadingName.ENVIRONMENTS, {"environments": "staging"}),
        ),
    )

    facts = reading["C2"]
    named = [f.detail["environment"] for f in facts.facts_for(PointId("C2.k"))]
    assert named == ["qa", "live"]
    assert [f.detail["environment"] for f in facts.facts_for(PointId("C2.m"))] == [
        "live"
    ]
    assert facts.nothing_found == ["C2.n"]


def test_error_identity_finds_the_students_code_naming_the_tool_with_an_identity() -> (
    None
):
    tool = NamedReading(ReadingName.ERROR_IDENTITY, {"tool": "Lanternlog"})
    other = NamedReading(ReadingName.ERROR_IDENTITY, {"tool": "posthog"})

    reading, _ = read("placeholder-email", points(C3_k=tool, C3_m=other))

    (fact,) = reading["C3"].facts_for(PointId("C3.k"))
    assert fact.credited_to == "student"
    assert fact.detail["files"]
    assert "Lanternlog" in fact.text
    assert reading["C3"].nothing_found == ["C3.m"]


def test_error_identity_finds_a_tool_that_names_its_user_with_set_user() -> None:
    tool = NamedReading(ReadingName.ERROR_IDENTITY, {"tool": "Lanternlog"})
    set_user = {"identify(distinct_id=": "set_user(id=", "distinct_id": "user"}

    reading, _ = read("placeholder-email", points(C3_k=tool), set_user)

    (fact,) = reading["C3"].facts_for(PointId("C3.k"))
    assert fact.detail["files"]


def test_fix_in_production_finds_a_merged_fix_in_the_last_deployment_there() -> None:
    live = NamedReading(ReadingName.FIX_IN_PRODUCTION, {"environment": "live"})
    nowhere = NamedReading(ReadingName.FIX_IN_PRODUCTION, {"environment": "prod"})

    reading, _ = read("both-environments", points(C3_k=live, C3_m=nowhere))

    (fact,) = reading["C3"].facts_for(PointId("C3.k"))
    assert fact.detail["pull_request"] == 7
    assert reading["C3"].nothing_found == ["C3.m"]


def test_a_declared_link_point_looks_for_nothing_in_the_repository() -> None:
    course = points(C2_k=DECLARED_LINK, C3_m=DECLARED_LINK)

    reading, asked = read("both-environments", course)

    assert reading["C2"].not_visible == ["C2.k"]
    assert reading["C3"].not_visible == ["C3.m"]
    assert all(
        not c.facts and not c.nothing_found for c in reading.competencies.values()
    )
    assert not [p for p in asked if re.search(r"/(actions|deployments|rules)/?", p)]
    assert reading.changed_files
