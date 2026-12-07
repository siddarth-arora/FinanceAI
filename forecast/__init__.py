"""Research-only expected-return forecasts for the walk-forward experiment.

This package consumes the baseline (``src``) and never the reverse. Nothing here
changes the baseline's financial contract: the deployed pipeline, API and agent
still use historical arithmetic means. Forecasts are compared against that
baseline in ``forecast.experiment`` only.
"""
