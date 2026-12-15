from pathlib import Path

import pytest
from course_folders import A_PROOF, the_solid_and_outstanding_points

from app.content import CompetencyContent, ContentError, Html, Waiting, parse_competency

HEAD = "---\ncompetency: C1\n---\n\n"
BELOW_THE_TOP = ("not-yet", "understand", "redo")
GROUP_BLOCK_IDS = {"Willow": "willow", "Cedar": "cedar"}


def parse(body: str) -> CompetencyContent:
    return parse_competency(
        HEAD + body, GROUP_BLOCK_IDS, to_get_there_levels=BELOW_THE_TOP
    )


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            "## S {#s minutes=5}\n\n::: answr\nx\n:::\n",
            id="a typo would serve the answer as text",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n::: answer\nx\n",
            id="never closed",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n:::\n",
            id="closes nothing",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n::: answer\nx\n:::\n",
            id="an answer with no field to unlock it",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n::: willow\nx\n:::\n",
            id="one Group's block only",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\nRead the Banding Anchors.\n",
            id="a banding anchor, meant for the Instructor alone",
        ),
        pytest.param(
            "## S {#s}\n\nx\n",
            id="no timing",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n## T {#s minutes=5}\n",
            id="two steps, one id",
        ),
        pytest.param(
            "## S {#s minutes=5}\n\n::: point {#C1.d band=Great}\nx\n:::\n",
            id="a band no point can have",
        ),
    ],
)
def test_the_loader_refuses(body: str) -> None:
    with pytest.raises(ContentError):
        parse(body + CLOSING)


@pytest.mark.parametrize(
    "body",
    [
        "## S {#s minutes=5}\n\nRequests a day: TO VALIDATE.\n",
        "## S {#s minutes=5}\n\n::: field {#f}\nx\n:::\n\n"
        "::: answer\n| a | b |\n|---|---|\n| 1 | TO VALIDATE |\n:::\n",
    ],
)
def test_a_figure_waiting_on_validation_is_never_served_not_even_in_an_answer(
    body: str,
) -> None:
    with pytest.raises(ContentError, match="TO VALIDATE"):
        parse(body)


def test_a_figure_waiting_on_validation_stays_in_an_html_comment_beside_a_blank() -> (
    None
):
    page = parse(
        "## S {#s minutes=5}\n\nRequests a day: — <!-- TO VALIDATE: the requests -->\n"
        + CLOSING
    ).for_group("Willow")

    assert "TO VALIDATE" not in repr(page)
    block = page.steps[0].blocks[0]
    assert isinstance(block, Html)
    assert "Requests a day: —" in block.html


def test_a_code_fence_may_show_a_directive() -> None:
    page = parse("## S {#s minutes=5}\n\n```\n::: answer\n```\n" + CLOSING).for_group(
        "Willow"
    )

    block = page.steps[0].blocks[0]
    assert isinstance(block, Html)
    assert "::: answer" in block.html


def test_authoring_notes_are_stripped() -> None:
    page = parse(
        "<!-- NOTE-1 -->\n## S {#s minutes=5}\n\n::: instructor\nNOTE-2\n:::\n\nText.\n"
        + CLOSING
    ).for_group("Cedar")

    assert "NOTE" not in repr(page)


SNAPSHOTS = {
    "example.json": {
        "document": {"store": {"shape:a": {"id": "shape:a"}}, "schema": {}}
    },
    "willow.json": {
        "document": {"store": {"shape:o": {"id": "shape:o"}}, "schema": {}}
    },
    "math.json": {"document": {"store": {"shape:m": {"id": "shape:m"}}, "schema": {}}},
}


def check_points(n: int, point: str = "C1.a") -> str:
    return "".join(
        f"::: check-point {{#cp-{i} point={point}}}\nCheck point {i}.\n:::\n"
        for i in range(n)
    )


def drawing_step(
    willow_points: int = 3,
    head: str = "{#redraw minutes=10 kind=drawing}",
    point: str = "C1.a",
) -> str:
    return (
        f"## Redraw {head}\n\n"
        "::: example-drawing {src=example.json}\nA simpler system, drawn.\n:::\n\n"
        "::: willow\n::: canvas\nFrom the click to the summary.\n:::\n\n"
        "::: reference-drawing {src=willow.json}\nThe Willow chain.\n\n"
        f"{check_points(willow_points, point)}:::\n:::\n\n"
        "::: cedar\n::: canvas\nFrom the button to the test.\n:::\n\n"
        "::: reference-drawing {src=math.json}\nThe Cedar chain.\n\n"
        f"{check_points(3, point)}:::\n:::\n"
    )


CLOSING = (
    "## Close {#closing minutes=0 kind=closing}\n\n"
    f"::: point {{#C1.a band=Basic reading=declared-link}}\nA.\n\n{A_PROOF}:::\n"
    + the_solid_and_outstanding_points("C1")
)


def parse_drawing(body: str) -> CompetencyContent:
    return parse_competency(
        HEAD + body,
        GROUP_BLOCK_IDS,
        drawings=lambda src: SNAPSHOTS[src],
        to_get_there_levels=BELOW_THE_TOP,
    )


def test_a_drawing_step_has_an_example_a_canvas_and_a_reference_with_its_check_points() -> (  # noqa: E501
    None
):
    from app.content import Canvas, ExampleDrawing, ReferenceDrawing

    step = parse_drawing(drawing_step() + CLOSING).for_group("Willow").steps[0]

    assert step.kind == "drawing" and not step.optional
    example, canvas, reference = (b for b in step.blocks if not hasattr(b, "html"))
    assert (
        isinstance(example, ExampleDrawing)
        and example.snapshot == SNAPSHOTS["example.json"]
    )
    assert "simpler system" in example.caption_html
    assert isinstance(canvas, Canvas) and "From the click" in canvas.prompt_html
    assert (
        isinstance(reference, ReferenceDrawing)
        and reference.snapshot == SNAPSHOTS["willow.json"]
    )
    assert "Willow chain" in reference.caption_html
    assert [(c.id, c.point) for c in reference.check_points] == [
        ("cp-0", "C1.a"),
        ("cp-1", "C1.a"),
        ("cp-2", "C1.a"),
    ]
    assert "Check point 1." in reference.check_points[1].html


def test_a_group_receives_its_own_reference_drawing() -> None:
    step = parse_drawing(drawing_step() + CLOSING).for_group("Cedar").steps[0]

    assert step.reference is not None
    assert step.reference.snapshot == SNAPSHOTS["math.json"]
    assert "Cedar chain" in step.reference.caption_html


def test_any_step_but_the_closing_one_may_be_optional() -> None:
    page = parse_drawing(
        "## Read {#read minutes=5 optional=yes}\n\nx\n\n"
        "## Redo {#redo minutes=5 optional=yes}\n\n::: field {#f}\nx\n:::\n\n"
        + drawing_step(head="{#more minutes=0 kind=drawing optional=yes}")
        + TRANSFER.replace("kind=transfer", "kind=transfer optional=yes")
        + CLOSING
    ).for_group("Willow")

    assert [(s.kind, s.optional) for s in page.steps] == [
        ("read", True),
        ("answer", True),
        ("drawing", True),
        ("transfer", True),
        ("closing", False),
    ]


def test_the_closing_step_is_never_optional() -> None:
    with pytest.raises(ContentError, match="the closing step is never optional"):
        parse(CLOSING.replace("kind=closing", "kind=closing optional=yes"))


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            drawing_step(willow_points=2) + CLOSING,
            id="fewer than 3 check points",
        ),
        pytest.param(
            drawing_step(willow_points=6) + CLOSING,
            id="more than 5",
        ),
        pytest.param(
            drawing_step(point="C1.z") + CLOSING,
            id="a check point beside no point of the Competency",
        ),
        pytest.param(
            drawing_step().replace("kind=drawing", "kind=answer") + CLOSING,
            id="a canvas outside a drawing step",
        ),
        pytest.param(
            drawing_step().replace(
                "::: canvas\nFrom the click to the summary.\n:::\n", ""
            )
            + CLOSING,
            id="no canvas",
        ),
        pytest.param(
            drawing_step().replace("src=example.json", "src=missing.json") + CLOSING,
            id="a drawing that isn't there",
        ),
    ],
)
def test_the_loader_refuses_a_drawing_step(body: str) -> None:
    with pytest.raises(ContentError):
        parse_drawing(body)


def test_a_drawing_is_read_from_the_course_folder_and_never_outside_it(
    tmp_path: Path,
) -> None:
    import json

    from app.content import load_content

    (tmp_path / "drawings").mkdir()
    for name, snapshot in SNAPSHOTS.items():
        (tmp_path / "drawings" / name).write_text(json.dumps(snapshot))
    text = HEAD + drawing_step().replace("src=", "src=drawings/") + CLOSING
    (tmp_path / "c1.md").write_text(text)

    reference = (
        load_content(tmp_path, GROUP_BLOCK_IDS, to_get_there_levels=BELOW_THE_TOP)
        .competencies["C1"]
        .for_group("Willow")
        .steps[0]
        .reference
    )
    assert reference is not None
    assert reference.snapshot == SNAPSHOTS["willow.json"]

    (tmp_path / "c1.md").write_text(
        text.replace("src=drawings/example.json", "src=../c1.md")
    )
    loading = load_content(tmp_path, GROUP_BLOCK_IDS, to_get_there_levels=BELOW_THE_TOP)
    assert loading.problems != []


TRANSFER = (
    "## Transfer {#transfer minutes=5 kind=transfer fills=C1.a}\n\n"
    "::: field {#project}\nThe project\n:::\n\n"
    "::: field {#plan kind=text}\nYour plan\n:::\n\n"
)


def test_a_transfer_names_the_point_whose_to_get_there_it_fills() -> None:
    step = parse(TRANSFER + CLOSING).for_group("Willow").steps[0]

    assert (step.kind, step.fills) == ("transfer", "C1.a")


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            TRANSFER.replace(" fills=C1.a", "") + CLOSING,
            id="fills no point",
        ),
        pytest.param(
            TRANSFER.replace("fills=C1.a", "fills=C1.z") + CLOSING,
            id="fills a point the Competency doesn't have",
        ),
        pytest.param(
            TRANSFER.replace("{#project}", "{#where}") + CLOSING,
            id="no project field: the Evidence Project is its default",
        ),
        pytest.param(
            "## S {#s minutes=5 kind=closng}\n\nx\n" + CLOSING,
            id="a kind no step has",
        ),
        pytest.param(
            CLOSING.replace(A_PROOF, f"{A_PROOF}\n{A_PROOF}", 1),
            id="two proof sentences",
        ),
    ],
)
def test_the_loader_refuses_a_transfer_or_closing_step(body: str) -> None:
    with pytest.raises(ContentError):
        parse(body)


def test_a_choice_field_offers_its_options_in_order() -> None:
    page = parse(
        "## S {#s minutes=5}\n\n"
        '::: field {#red kind=choice options="none|architecture|test"}\n'
        "Which job goes red?\n:::\n" + CLOSING
    ).for_group("Willow")

    (field,) = page.steps[0].fields
    assert (field.kind, field.options) == ("choice", ("none", "architecture", "test"))
    assert "Which job goes red?" in field.label_html
    assert field.correct is None


def test_a_choice_field_may_name_its_correct_option() -> None:
    page = parse(
        "## S {#s minutes=5}\n\n"
        '::: field {#red kind=choice options="none|test" correct="test"}\n'
        "Which job goes red?\n:::\n" + CLOSING
    ).for_group("Willow")

    (field,) = page.steps[0].fields
    assert field.correct == "test"


CHOICE = (
    '## S {#s minutes=5}\n\n::: field {#f kind=choice options="a|b"}\nPick.\n:::\n\n'
)


def test_a_choice_field_may_name_the_point_it_checks() -> None:
    page = parse(
        CHOICE.replace('options="a|b"', 'options="a|b" point=C1.a') + CLOSING
    ).for_group("Willow")

    assert page.steps[0].fields[0].point == "C1.a"


def test_a_choice_field_need_not_name_a_point() -> None:
    page = parse(CHOICE + CLOSING).for_group("Willow")

    assert page.steps[0].fields[0].point is None


@pytest.mark.parametrize(
    ("attrs", "problem"),
    [
        pytest.param(
            'kind=choice options="a|b" point=C1.z',
            "field f: point=C1.z, which is no point of C1",
            id="a point the Competency doesn't have",
        ),
        pytest.param(
            "kind=line point=C1.a",
            "field f: point= goes with kind=choice",
            id="a point on a line field",
        ),
        pytest.param(
            "kind=text point=C1.a",
            "field f: point= goes with kind=choice",
            id="a point on a text field",
        ),
    ],
)
def test_the_loader_refuses_a_field_point(attrs: str, problem: str) -> None:
    body = f"## S {{#s minutes=5}}\n\n::: field {{#f {attrs}}}\nPick.\n:::\n\n"
    with pytest.raises(ContentError, match=problem):
        parse(body + CLOSING)


@pytest.mark.parametrize(
    "attrs",
    [
        pytest.param(
            "kind=choice",
            id="no options to choose from",
        ),
        pytest.param(
            'kind=choice options="only"',
            id="one option is no choice",
        ),
        pytest.param(
            'kind=line options="a|b"',
            id="options on a field that cannot show them",
        ),
        pytest.param(
            'kind=choice options="a|b" correct="c"',
            id="a correct option that is not offered",
        ),
        pytest.param(
            "kind=line correct=a",
            id="a correct option on a field that offers none",
        ),
    ],
)
def test_the_loader_refuses_a_choice_field_without_two_options(attrs: str) -> None:
    with pytest.raises(ContentError):
        parse(
            f"## S {{#s minutes=5}}\n\n::: field {{#f {attrs}}}\nPick.\n:::\n" + CLOSING
        )


RANK = "## Rank {#rank minutes=5}\n\n::: field {#ranking}\nYour ranking.\n:::\n\n"
GROUP_FIELDS = (
    "::: willow\n::: field {#f}\nO.\n:::\n:::\n\n"
    "::: cedar\n::: field {#f}\nM.\n:::\n:::\n"
)


def test_a_step_that_waits_serves_its_shared_part_and_the_marker_until_then() -> None:
    page = parse(
        RANK + "## Fix {#fix minutes=5 after=rank}\n\nThe Worked Example.\n\n"
        "::: waiting\nSend your ranking first.\n:::\n\n" + GROUP_FIELDS + CLOSING
    ).for_group("Willow")

    fix = page.step("fix")
    assert fix is not None
    assert fix.after == "rank"
    assert [f.id for f in fix.fields] == ["f"]
    assert "Send your ranking first" not in repr(fix.blocks)
    assert ["Worked Example" in getattr(b, "html", "") for b in fix.waiting] == [
        True,
        False,
    ]
    marker = fix.waiting[-1]
    assert isinstance(marker, Waiting)
    assert "Send your ranking first" in marker.html
    assert "O." not in repr(fix.waiting)


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            RANK + "## Fix {#fix minutes=5 after=nowhere}\n\n" + GROUP_FIELDS,
            id="an unknown step",
        ),
        pytest.param(
            "## Fix {#fix minutes=5 after=rank}\n\n" + GROUP_FIELDS + "\n" + RANK,
            id="a later step",
        ),
        pytest.param(
            RANK + "## Fix {#fix minutes=5 after=fix}\n\n" + GROUP_FIELDS,
            id="itself",
        ),
        pytest.param(
            "## Rank {#rank minutes=5}\n\nRead.\n\n"
            "## Fix {#fix minutes=5 after=rank}\n\n" + GROUP_FIELDS,
            id="no answer",
        ),
        pytest.param(
            RANK + "## Fix {#fix minutes=5 after=rank}\n\n"
            "::: field {#f}\nShared.\n:::\n",
            id="a field it can't withhold",
        ),
        pytest.param(
            RANK + "## Fix {#fix minutes=5}\n\n::: waiting\nx\n:::\n\n" + GROUP_FIELDS,
            id="a marker in a step that waits for none",
        ),
    ],
)
def test_the_loader_refuses_a_step_that_waits(body: str) -> None:
    with pytest.raises(ContentError):
        parse(body + CLOSING)
