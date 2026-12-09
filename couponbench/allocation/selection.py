"""Coupon choice for a work order whose teams have eligible candidates.

Each team receives at most the two nearest acceptable coupons, which is all
that is needed for two teams: a team can only be blocked by the other team's
single chosen coupon. Fulfilling as many teams as possible comes first; the
only way to lose a fulfilment is when both teams share a single acceptable
coupon. When the nearest coupons clash, moving the team whose runner-up loses
the least distance keeps the result Pareto-efficient. On equal runner-up
costs survey moves, leaving drift on its nearest coupon for a deterministic
receipt.
"""
from .contracts import Receipt


def _distinct(choices, taken):
    return next((choice for choice in choices if choice.coupon != taken), None)


def choose(order, survey_choices, drift_choices):
    survey = next(iter(survey_choices), None)
    drift = next(iter(drift_choices), None)
    if survey is None:
        return Receipt(order.order_id, None, drift)
    if drift is None or drift.coupon != survey.coupon:
        return Receipt(order.order_id, survey, drift)
    # The nearest coupon is shared. A runner-up for either team serves both.
    survey_runner = _distinct(survey_choices, drift.coupon)
    drift_runner = _distinct(drift_choices, survey.coupon)
    survey_cost = None if survey_runner is None else survey_runner.distance - survey.distance
    drift_cost = None if drift_runner is None else drift_runner.distance - drift.distance
    if survey_cost is not None and (drift_cost is None or survey_cost <= drift_cost):
        return Receipt(order.order_id, survey_runner, drift)
    if drift_cost is not None:
        return Receipt(order.order_id, survey, drift_runner)
    # Only one coupon satisfies either team: one team must go without.
    return Receipt(order.order_id, survey, None)
