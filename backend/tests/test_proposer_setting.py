import pytest
from conftest import MakeClient
from courses_under_test import DEMO_COURSE, CourseFolder
from eval_path_helpers import ADA, Clock
from machine_helpers import KEY, on_the_day

from app.settings import Settings

SETTINGS_OF_THE_PAST = {
    "WORKSPACE_AI_PROVIDER_URL": "https://ai-provider.invalid/v1",
    "WORKSPACE_AI_PROVIDER_MODEL": "fictional-model",
    "WORKSPACE_AI_PROVIDER_KEY": "",
    "WORKSPACE_PROPOSER_MINIMUM_INTERVAL_SECONDS": "not a number",
}


@pytest.fixture
def course() -> CourseFolder:
    return DEMO_COURSE


@pytest.mark.parametrize(
    ("proposer", "key", "sign_in", "proposes"),
    [
        ("auto", KEY, "fake", "Claude Code"),
        ("auto", KEY, "github", "Claude Code"),
        ("auto", "", "fake", "the fake"),
        ("auto", "", "github", None),
        ("fake", KEY, "github", "the fake"),
        ("fake", "", "github", "the fake"),
        ("off", KEY, "fake", None),
        ("off", "", "fake", None),
    ],
)
def test_who_proposes_for_each_value_of_the_setting_with_and_without_the_key(
    make_client: MakeClient,
    test_settings: Settings,
    proposer: str,
    key: str,
    sign_in: str,
    proposes: str | None,
) -> None:
    settings = test_settings.model_copy(
        update={
            "proposer": proposer,
            "proposals_key": key,
            "sign_in": sign_in,
            "repository_reading": "fake",
        }
    )
    day = on_the_day(make_client, settings, Clock())
    day.send(ADA, "My answer.")
    day.pass_time(5)

    lent = day.machine.ask().status_code == 200
    proposed = day.proposal(ADA, 1) is not None

    assert (lent, proposed) == (proposes == "Claude Code", proposes == "the fake")


def test_an_instance_that_still_has_the_settings_of_the_past_ignores_them(
    make_client: MakeClient,
    test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in SETTINGS_OF_THE_PAST.items():
        monkeypatch.setenv(name, value)
    settings = Settings(**test_settings.model_dump(exclude_unset=True))

    day = on_the_day(make_client, settings, Clock())
    day.send(ADA, "My answer.")
    day.pass_time(5)

    assert day.proposal(ADA, 1) is not None
