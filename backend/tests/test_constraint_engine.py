import pytest
from pydantic import ValidationError
from app.schemas.constraint import ConstraintInput
from app.constraint_engine.evaluator import ConstraintEngine


def test_valid_price_range():
    inp = ConstraintInput(
        cost_price=52.0,
        mrp=68.0,
        max_discount_pct=15.0,
        min_margin_pct=10.0,
        available_stock=120
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is True
    assert res.min_allowed_price == 57.80
    assert res.max_allowed_price == 68.00
    assert res.status_title == "VALID PRICE RANGE"


def test_margin_conflict():
    inp = ConstraintInput(
        cost_price=60.0,
        mrp=68.0,
        max_discount_pct=10.0,
        min_margin_pct=20.0,
        available_stock=50
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is False
    assert res.status_title == "NO VALID PRICE RANGE"
    assert any("exceeds MRP" in r for r in res.conflict_reasons)


def test_mrp_lower_than_cost():
    inp = ConstraintInput(
        cost_price=100.0,
        mrp=80.0,
        max_discount_pct=5.0,
        min_margin_pct=5.0,
        available_stock=10
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is False
    assert any("cannot exceed MRP" in r for r in res.conflict_reasons)


def test_boundary_values():
    inp = ConstraintInput(
        cost_price=50.0,
        mrp=50.0,
        max_discount_pct=0.0,
        min_margin_pct=0.0,
        available_stock=0
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is True
    assert res.min_allowed_price == 50.0
    assert res.max_allowed_price == 50.0


def test_max_price_change_valid_restriction():
    # Current price = 60, max change = 10% -> [54.0, 66.0]
    # Cost = 50, MRP = 68, max_disc = 25% (51.0), min_margin = 10% (55.56)
    # Effective range should tighten to [55.56, 66.0]
    inp = ConstraintInput(
        cost_price=50.0,
        mrp=68.0,
        max_discount_pct=25.0,
        min_margin_pct=10.0,
        max_price_change_pct=10.0,
        current_price=60.0,
        available_stock=80
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is True
    assert res.min_allowed_price == 55.56
    assert res.max_allowed_price == 66.00
    assert any(c.label == "Max price change respected" and c.passed for c in res.checks)


def test_max_price_change_conflict():
    # Current price = 50, max change = 5% -> ceiling = 52.50
    # Cost = 52, min margin = 10% -> floor = 57.78 > ceiling 52.50 => conflict!
    inp = ConstraintInput(
        cost_price=52.0,
        mrp=68.0,
        max_discount_pct=15.0,
        min_margin_pct=10.0,
        max_price_change_pct=5.0,
        current_price=50.0,
        available_stock=100
    )
    res = ConstraintEngine.evaluate(inp)
    assert res.is_valid is False
    assert res.status_title == "NO VALID PRICE RANGE"
    assert any("price change ceiling" in r for r in res.conflict_reasons)


def test_negative_values_rejected():
    with pytest.raises(ValidationError):
        ConstraintInput(
            cost_price=-10.0,
            mrp=50.0,
            max_discount_pct=10.0,
            min_margin_pct=10.0,
            available_stock=10
        )
