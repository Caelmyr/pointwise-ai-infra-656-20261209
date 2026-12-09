"""Coupon choice for a work order whose teams have eligible candidates."""
from .contracts import Receipt


def choose(order, survey_choices, drift_choices):
    survey = next(iter(survey_choices), None)
    drift = next((choice for choice in drift_choices
                  if survey is None or survey.coupon != choice.coupon), None)
    return Receipt(order.order_id, survey, drift)
