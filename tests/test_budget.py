from datetime import date, timedelta

import pytest

from rp import budget, checks, profile

TODAY = date(2026, 12, 19)


def test_whole_task_matches_the_project_definition():
    low, high = budget.total(1.5484, 0)
    assert (round(low, 2), round(high, 2)) == (11.23, 29.81)


def test_tax_is_added_to_every_step():
    assert budget.total(1.5484, 20) == pytest.approx([x * 1.2 for x in budget.total(1.5484, 0)])


@pytest.mark.parametrize("usd, colour", [(None, "yellow"), (30, "green"), (29.99, "yellow"), (11, "yellow"), (10.99, "red"), (0, "red")])
def test_credit_colours(usd, colour):
    assert budget.credit_state(usd, TODAY, 11, 30, TODAY)[0] == colour


def test_old_balance_must_be_typed_again():
    assert budget.credit_state(100, TODAY - timedelta(days=31), 11, 30, TODAY)[0] == "yellow"


def test_everything_explains_itself_without_prices(tmp_path):
    for check in (checks.gpu_prices(tmp_path), checks.gpu_key(tmp_path), checks.credits(tmp_path, 0, TODAY), checks.run_limit(tmp_path, 0, None)):
        assert check.colour == "yellow" and check.next_step


def test_a_typo_in_the_profile_is_refused(tmp_path):
    (tmp_path / "bad.yaml").write_text("name: x\nrams: {}\n")
    with pytest.raises(ValueError, match="rams"):
        profile.load(tmp_path, "bad")


def test_real_profile_loads():
    from rp.cli import ROOT
    assert profile.load(ROOT / "profiles", "so100-fc").cameras["wrist"] is None
