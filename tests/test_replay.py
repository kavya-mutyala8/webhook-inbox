from conftest import signed_post
import app as app_module


def test_forward_failure_returns_202(client, monkeypatch):
    def _failing_save(*args, **kwargs):
        return "failed_forward"

    monkeypatch.setattr(app_module, "save_event_and_state", _failing_save)

    payload = {
        "event_id": "evt_202_test",
        "order_id": "ord_202",
        "status": "paid",
        "version": 2,
        "source": "payment",
        "timestamp": "2026-12-14T12:00:00Z",
    }
    res = signed_post(client, payload)
    assert res.status_code == 202