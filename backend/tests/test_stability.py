import pytest
from pydantic import ValidationError
from app.services.stability import History, evaluate


def history(pattern, **options):
    outcomes = dict(p="pass", f="fail", i="infra", s="skip")
    return History(repo="shop", environment="qa", test_name="cart", runs=[
        dict(run_id=str(i), revision="abc", outcome=outcomes[c])
        for i, c in enumerate(pattern)], **options)


@pytest.mark.parametrize("pattern,action", [
    ("pfpfpfpppp", "quarantine"), ("pfpfpfppp", "keep"),
    ("pppppppfff", "review"), ("pfpfpfppppi", "keep"),
    ("pfpfpfpppps", "keep"), ("ffpffpffpp", "review"),
    ("pfpfpfppppp", "keep"),
])
def test_policy(pattern, action):
    assert evaluate(history(pattern, owner="qa", critical=False)).action == action


def test_protection_and_evidence():
    for opts in [dict(owner="qa"), dict(critical=False)]:
        result = evaluate(history("pfpfpfpppp", **opts))
        assert result.action == "review"
        assert result.failure_rate == .3 and result.transitions == 6
        assert result.evidence == list(map(str, range(10)))


def test_recovery():
    data = history("p" * 10, quarantined=True)
    assert evaluate(data).action == "reinstate"
    data.runs[0].revision = "older"
    assert evaluate(data).action == "review"


def test_duplicate():
    data = history("pp").model_dump()
    data["runs"][1]["run_id"] = "0"
    with pytest.raises(ValidationError):
        History(**data)


def test_api_contract():
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.api.routes import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    url = "/api/v1/stability/evaluate"
    body = history("pfpfpfpppp", critical=False, owner="qa").model_dump()
    assert client.post(url, json=body).json()["action"] == "quarantine"
    assert client.post(url, json={**body, "runs": []}).status_code == 422
