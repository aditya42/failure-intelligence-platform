from app.schemas import FailureCreate
from app.services.jobs import payload_digest


def test_payload_digest_is_stable_and_sensitive():
    one = FailureCreate(test_name="checkout", suite="smoke", run_id="1", repo="demo")
    two = FailureCreate.model_validate(one.model_dump())
    assert payload_digest(one) == payload_digest(two)
    two.run_id = "2"
    assert payload_digest(one) != payload_digest(two)
