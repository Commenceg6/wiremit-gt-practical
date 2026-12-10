"""Transfer fee calculation (Task 2).

The original version:

    def calculate_fee(amount):
        fee = amount * 0.3
        if fee < 2:
            fee == 2
        return round(fee)

What was wrong:
  1. 0.3 is 30%. The fee is 3%, so the rate is 0.03.
  2. `fee == 2` compares and throws the result away, so the minimum never applied.
  3. round(fee) rounds to whole dollars (3.60 becomes 4). Fees are in cents.
  4. Floats can't hold most cent values exactly, so money should use Decimal.
     (Python's round() also rounds halves to even: 2.265 would become 2.26.)
"""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")
MINIMUM_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def calculate_fee(amount: Decimal) -> Decimal:
    """3% of the amount, rounded half-up to the cent, with a minimum of 2.00."""
    if not isinstance(amount, Decimal):
        amount = Decimal(str(amount))
    if amount <= 0:
        raise ValueError("amount must be greater than zero")
    fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MINIMUM_FEE)
