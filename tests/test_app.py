"""Open the real app without a browser and visit every tab. Uses the stored data, no internet."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.indicators import INDICATORS
from views.common import TABS

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def run(**state) -> AppTest:
    app = AppTest.from_file(APP, default_timeout=30)
    for key, value in state.items():
        app.session_state[key] = value
    return app.run()


def check(app: AppTest) -> None:
    assert not app.exception
    assert not app.error


@pytest.mark.parametrize("tab", TABS.values())
def test_every_tab_opens(tab):
    app = run(tab=tab)
    check(app)
    assert len(app.main) > 0


@pytest.mark.parametrize("name", INDICATORS)
def test_every_indicator_opens(name):
    for tab in ("overview", "rankings", "compare", "relationships"):
        check(run(tab=TABS[tab], indicator=name))


def test_year_goes_back_to_the_default_when_the_indicator_changes():
    app = run()
    app.slider(key="year").set_value(1900).run()
    app.selectbox(key="indicator").set_value("Adult obesity").run()
    check(app)
    assert app.slider(key="year").value == 2024


def test_question_sets_the_filters():
    app = run()
    app.text_input(key="question").set_value("Which country had the lowest child mortality in 2010?").run()
    check(app)
    assert app.session_state["tab"] == TABS["rankings"]
    assert app.selectbox(key="indicator").value == "Child mortality (under 5)"
    assert app.slider(key="year").value == 2010


def test_question_about_a_year_without_data_warns():
    app = run()
    app.text_input(key="question").set_value("obesity in 1950").run()
    check(app)
    assert "no data for 1950" in app.sidebar.warning[0].value


def test_choices_survive_switching_tabs():
    app = run(tab=TABS["compare"])
    app.multiselect(key="compare_countries").set_value(["Japan"]).run()
    app.session_state["tab"] = TABS["about"]
    app.run()
    app.session_state["tab"] = TABS["compare"]
    app.run()
    check(app)
    assert app.multiselect(key="compare_countries").value == ["Japan"]
