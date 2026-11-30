from app.services.correlation import CorrelationCandidate, correlate


def test_generic_root_does_not_group_unrelated_failures():
    one = CorrelationCandidate("TEST_AUTOMATION_FAILURE", "Automation Harness / Locator", None, ["checkout", "button"])
    two = CorrelationCandidate("TEST_AUTOMATION_FAILURE", "Automation Harness / Locator", None, ["header", "menu"])
    assert correlate(one, [two]).previous_incidents == 0


def test_related_generic_root_can_match():
    one = CorrelationCandidate("TEST_AUTOMATION_FAILURE", "Automation Harness / Locator", None, ["checkout", "button"])
    two = CorrelationCandidate("TEST_AUTOMATION_FAILURE", "Automation Harness / Locator", None, ["checkout", "button"])
    assert correlate(one, [two]).previous_incidents == 1
