from dataclasses import replace

from trips.services.recommendation import RouteScore, recommend

CALM = RouteScore(0, 0, 0, 0.0, 10)


def test_fewest_severe_miles_beats_everything_after_it():
    result = recommend(
        [replace(CALM, severe_miles=5), replace(CALM, high_miles=90, hours=20)]
    )
    assert (result.best, result.decided_by) == (1, "severe_miles")


def test_high_miles_come_second():
    result = recommend(
        [
            replace(CALM, high_miles=50),
            replace(CALM, high_miles=20, average_risk=1.5),
        ]
    )
    assert (result.best, result.decided_by) == (1, "high_miles")


def test_average_risk_comes_third():
    result = recommend(
        [replace(CALM, average_risk=0.8), replace(CALM, hours=12)]
    )
    assert (result.best, result.decided_by) == (1, "average_risk")


def test_shortest_time_breaks_a_tie():
    result = recommend([replace(CALM, hours=12), CALM])
    assert (result.best, result.decided_by) == (1, "hours")


def test_a_gap_too_small_to_show_counts_as_a_tie():
    result = recommend(
        [replace(CALM, average_risk=0.004), replace(CALM, hours=14)]
    )
    assert (result.best, result.decided_by) == (0, "hours")


def test_no_travel_miles_rule_a_route_out_first():
    result = recommend(
        [replace(CALM, no_travel_miles=10), replace(CALM, severe_miles=200)]
    )
    assert (result.best, result.decided_by) == (1, "no_travel_miles")
    assert result.safe_to_travel


def test_flags_when_every_route_has_no_travel_miles():
    result = recommend([replace(CALM, no_travel_miles=10)] * 2)
    assert not result.safe_to_travel


def test_reason_explains_why_the_fastest_route_lost():
    stormy = replace(CALM, severe_miles=40)
    result = recommend(
        [stormy, replace(CALM, hours=11), replace(CALM, hours=12)]
    )
    assert (result.best, result.decided_by) == (1, "severe_miles")


def test_single_route_needs_no_reason():
    assert recommend([CALM]).decided_by is None
