from decimal import Decimal

import pytest

from app.fees import calculate_fee


@pytest.mark.parametrize(
    "amount, expected",
    [
        # the five cases from the brief
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
        # edge cases
        ("66.84", "2.01"),  # 2.0052: first amount whose fee is above the minimum
        ("120.00", "3.60"),  # cents kept, not rounded to a whole dollar
        ("75.50", "2.27"),  # 2.265 rounds half-up (round() would give 2.26)
    ],
)
def test_calculate_fee(amount, expected):
    assert calculate_fee(Decimal(amount)) == Decimal(expected)


def test_fee_always_has_cents():
    assert str(calculate_fee(Decimal("100"))) == "3.00"


@pytest.mark.parametrize("amount", ["0", "-5"])
def test_rejects_zero_and_negative(amount):
    with pytest.raises(ValueError):
        calculate_fee(Decimal(amount))
