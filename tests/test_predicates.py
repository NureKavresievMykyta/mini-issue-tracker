"""Мікроексперимент ЛР2: однакові за логікою перевірки для matches_status і matches_priority."""

import copy

import pytest

from app import services

CASES = {
    "status": ("OPEN", "CLOSED", "open"),
    "priority": ("high", "low", "High"),
}


def predicate(field):
    return getattr(services, f"matches_{field}")


@pytest.mark.parametrize("field", ["status", "priority"])
def test_none_means_no_filter(field):
    value, _, _ = CASES[field]
    assert predicate(field)({field: value}, None) is True


@pytest.mark.parametrize("field", ["status", "priority"])
def test_exact_match(field):
    value, _, _ = CASES[field]
    assert predicate(field)({field: value}, value) is True


@pytest.mark.parametrize("field", ["status", "priority"])
def test_other_value_does_not_match(field):
    value, other, _ = CASES[field]
    assert predicate(field)({field: value}, other) is False


@pytest.mark.parametrize("field", ["status", "priority"])
def test_case_sensitive(field):
    value, _, wrong_case = CASES[field]
    assert predicate(field)({field: value}, wrong_case) is False


@pytest.mark.parametrize("field", ["status", "priority"])
def test_input_not_modified(field):
    value, other, _ = CASES[field]
    issue = {field: value, "id": 1}
    before = copy.deepcopy(issue)
    predicate(field)(issue, other)
    assert issue == before
