"""Convert sampled profile weights to monetary targets without changing them."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
from typing import Any

from agent.formatting import format_allocation_display
from agent.profiles import ProfileResult, select_profiles


SUPPORTED_CURRENCIES = ("USD", "INR")
MINOR_UNIT = Decimal("0.01")


@dataclass(frozen=True)
class AllocationResult:
    """Exact decimal monetary targets and the unchanged source profile.

    Money serializes as decimal strings, while profile metrics and weights stay
    numeric decimals. numerical_residual records weight-sum floating-point drift;
    it is not leftover cash from a trade. No shares are bought by this operation.
    """

    amount: Decimal
    currency: str
    target_profile: ProfileResult
    target_amounts: dict[str, Decimal]
    numerical_residual: Decimal

    def to_dict(self, *, hide_dust: bool = False) -> dict[str, Any]:
        """Return precise targets plus a separate reconciled display view."""
        return {
            "mode": "fractional",
            "amount": format(self.amount, "f"),
            "currency": self.currency,
            "target_profile": self.target_profile.to_dict(),
            "target_amounts": {
                ticker: format(value, "f")
                for ticker, value in self.target_amounts.items()
            },
            "numerical_residual": format(self.numerical_residual, "f"),
            "display": format_allocation_display(
                self.amount, self.target_amounts, hide_dust=hide_dust,
            ),
            "notice": (
                "Target monetary allocations only; no trades, share counts, "
                "live prices, or currency conversion. Portfolio metrics describe "
                "the unchanged target weights."
            ),
        }


def validate_allocation_input(
    amount: str | int | float | Decimal, currency: str,
) -> tuple[Decimal, str]:
    """Validate a positive amount in whole minor units and a currency label."""
    if isinstance(amount, bool) or not isinstance(amount, (str, int, float, Decimal)):
        raise ValueError("Amount must be a finite positive decimal number.")
    try:
        value = Decimal(str(amount))
    except InvalidOperation as error:
        raise ValueError("Amount must be a finite positive decimal number.") from error
    if not value.is_finite() or value <= 0:
        raise ValueError("Amount must be a finite positive decimal number.")
    # Bound the supported input size, not the financial portfolio assumptions.
    # This keeps exact decimal calculations and downstream display manageable.
    if value > Decimal("999999999999.99"):
        raise ValueError("Amount must not exceed 999999999999.99.")
    with localcontext() as context:
        context.prec = max(28, len(value.as_tuple().digits) + 2)
        if value != value.quantize(MINOR_UNIT):
            raise ValueError("Amount must have at most two decimal places.")
        value = value.quantize(MINOR_UNIT)
    if not isinstance(currency, str) or currency.strip().upper() not in SUPPORTED_CURRENCIES:
        raise ValueError("Currency must be USD or INR; no conversion is performed.")
    return value, currency.strip().upper()


def allocate_amount(
    amount: str | int | float | Decimal,
    currency: str,
    payload: dict[str, Any],
    profile_name: str = "medium",
) -> AllocationResult:
    """Allocate to a profile selected and validated from the analysis payload.

    Accepting the analysis payload lets select_profiles verify the weights and
    their metrics rather than trusting an externally modified ProfileResult.
    Decimal products use the full round-trip string representation of each
    baseline float. Never normalize, round, or hide the target weights here.
    """
    value, currency = validate_allocation_input(amount, currency)
    if profile_name not in ("low", "medium", "high"):
        raise ValueError("Profile must be low, medium, or high.")
    profile = select_profiles(payload)[profile_name]
    targets, residual = exact_targets(value, profile.weights)
    return AllocationResult(value, currency, profile, targets, residual)


def exact_targets(value: Decimal, weights: dict[str, float]) -> tuple[dict[str, Decimal], Decimal]:
    """Exact budget x weight per ticker and the weight-sum residual.

    Shared by every allocation path so the money calculation exists once. Each
    product uses the full round-trip string of the binary64 weight; a binary64
    weight's decimal string can reach 324 fractional places, so the precision
    covers exact products and sums independent of the caller's context.
    """
    with localcontext() as context:
        context.prec = 400 + len(str(len(weights)))
        targets = {ticker: value * Decimal(str(weight)) for ticker, weight in weights.items()}
        residual = value - sum(targets.values(), Decimal(0))
    return targets, residual


def allocate_frontier_point(
    amount: str | int | float | Decimal,
    currency: str,
    payload: dict[str, Any],
    frontier_index: int,
    *,
    hide_dust: bool = False,
) -> dict[str, Any]:
    """Allocate to a validated frontier point (e.g. a preference-based bucket).

    The weights come from the payload through AnalysisTools, whose constructor
    re-validates every frontier point's metrics against its weights; the caller
    never supplies weights. Money uses the same exact_targets() and display
    reconciliation as allocate_amount().
    """
    from agent.tools import AnalysisTools

    value, currency = validate_allocation_input(amount, currency)
    point = AnalysisTools(payload).get_frontier_point(frontier_index)
    targets, residual = exact_targets(value, point["weights"])
    return {
        "mode": "fractional",
        "amount": format(value, "f"),
        "currency": currency,
        "frontier_index": frontier_index,
        "weights": dict(point["weights"]),
        "target_amounts": {ticker: format(target, "f") for ticker, target in targets.items()},
        "numerical_residual": format(residual, "f"),
        "display": format_allocation_display(value, targets, hide_dust=hide_dust),
        "notice": (
            "Target monetary allocations only; no trades, share counts, "
            "live prices, or currency conversion. Portfolio metrics describe "
            "the unchanged target weights."
        ),
    }
