import pytest
from conftest import MakeClient, store_on
from courses_under_test import DEMO_COURSE, CourseFolder
from dashboard_helpers import keep_record, propose, rows, student
from eval_path_helpers import ADA, Clock, answer, post_sets, start_eval
from fake_github import FakeGitHub

from app.settings import Settings


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


def test_opening_a_group_reads_again_the_records_kept_meanwhile(
    make_client: MakeClient, test_settings: Settings
) -> None:
    github = FakeGitHub()
    instance_store = store_on(github)
    eval_ = start_eval(make_client, test_settings, instance_store, Clock())
    assert rows(eval_.instructor)["ada-willow"]["record"] is None
    assert instance_store.record(student(ADA)).evidence_record() is None

    post_sets(store_on(github))
    keep_record(store_on(github), ADA, "validated", {"C1.b": "redo"})
    eval_.change("Willow", "open")

    assert rows(eval_.instructor)["ada-willow"]["record"] == "validated"


def test_polling_the_dashboard_makes_no_request_to_github(
    make_client: MakeClient, test_settings: Settings
) -> None:
    github = FakeGitHub()
    instance_store = store_on(github)
    post_sets(instance_store)
    keep_record(instance_store, ADA, "proposed", {"C1.b": "redo"})
    eval_ = start_eval(make_client, test_settings, instance_store, Clock())
    eval_.change("Willow", "open")
    answer(eval_.student(ADA), 1)
    propose(instance_store, ADA, "C1", 1, point="C1.b", level="done")
    requests = (github.reads, github.write_requests)

    polled = [rows(eval_.instructor) for _ in range(3)]

    assert (github.reads, github.write_requests) == requests
    assert polled[-1]["ada-willow"]["points"][0]["against_reading_day"] == "above"
