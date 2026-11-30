import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import launcher


@pytest.mark.parametrize("missing", ["REPO_URL", "REPO_BRANCH", "EXPECTED_DB"])
@pytest.mark.parametrize("value", [None, ""])          # GitHub passes an unset variable as ""
def test_refuses_to_run_without_repo_variables(monkeypatch, missing, value):
    sent = []
    monkeypatch.setattr(launcher.notify, "send", sent.append)
    monkeypatch.setattr(launcher, "Runpod", lambda key: pytest.fail("Runpod must not be contacted"))
    monkeypatch.setenv("REPO_URL", "https://github.com/x/AIENGINE-TEST.git")
    monkeypatch.setenv("REPO_BRANCH", "Sept_Run")
    monkeypatch.setenv("EXPECTED_DB", "fake_db")
    if value is None:
        monkeypatch.delenv(missing)
    else:
        monkeypatch.setenv(missing, value)
    assert launcher.main([]) == 1
    assert len(sent) == 1 and missing in sent[0] and "variable is not set" in sent[0]


def test_repo_label(monkeypatch):
    monkeypatch.setenv("REPO_URL", "https://github.com/x/AIENGINE-TEST.git")
    monkeypatch.setenv("REPO_BRANCH", "Sept_Run")
    assert launcher.repo_label() == "AIENGINE-TEST @ Sept_Run"


TIERS = [{"after_minutes": 0, "gpus": ["A4500", "A5000"]}, {"after_minutes": 60, "gpus": ["6000"]}]


def test_active_gpus_unlocks_tiers_over_time():
    assert launcher.active_gpus(0, TIERS) == ["A4500", "A5000"]
    assert launcher.active_gpus(59.9, TIERS) == ["A4500", "A5000"]
    assert launcher.active_gpus(60, TIERS) == ["A4500", "A5000", "6000"]   # cheap ones stay first


class FakeClock:
    def __init__(self):
        self.t = 1_000_000.0

    def time(self):
        return self.t

    def sleep(self, s):
        self.t += s


def _run_with_stock(monkeypatch, stock_at):
    """Simulate a launch where stock_at(minutes) says which GPUs are free at that moment."""
    clock = FakeClock()
    start = clock.t
    sent, created = [], []

    class FakeClient:
        def __init__(self, key):
            pass

        def list_pods(self):
            return []

        def gpu_stock(self):
            free = stock_at((clock.t - start) / 60)
            return {g: ("HIGH" if g in free else "NONE") for g in launcher.S.GPU_PREFERENCE}

        def create_pod(self, body):
            created.append(body["gpu"]["id"])

            class R:
                status_code = 201

                def json(self_inner):
                    return {"id": "p1", "gpu": {"id": body["gpu"]["id"]}, "dataCenterId": "X", "cost": 1}
            return R()

    monkeypatch.setattr(launcher, "time", clock)
    monkeypatch.setattr(launcher, "Runpod", FakeClient)
    monkeypatch.setattr(launcher.notify, "send", sent.append)
    monkeypatch.setattr(launcher.S, "GPU_TIERS", [
        {"after_minutes": 0, "gpus": ["NVIDIA RTX A4500", "NVIDIA RTX A5000"]},
        {"after_minutes": 60, "gpus": ["NVIDIA RTX A6000"]}])
    monkeypatch.setattr(launcher.S, "GPU_PREFERENCE",
                        ["NVIDIA RTX A4500", "NVIDIA RTX A5000", "NVIDIA RTX A6000"])
    monkeypatch.setattr(launcher.S, "ESCALATE_AFTER_MINUTES", 60)
    for k, v in {"REPO_URL": "https://github.com/x/R.git", "REPO_BRANCH": "b", "EXPECTED_DB": "d",
                 "RUNPOD_API_KEY": "k"}.items():
        monkeypatch.setenv(k, v)
    rc = launcher.main([])
    return rc, created, sent


def test_rtx6000_is_not_used_before_escalation(monkeypatch):
    # 6000 free from the start, A5000 frees up at minute 30: must wait for the A5000
    rc, created, sent = _run_with_stock(
        monkeypatch, lambda m: {"NVIDIA RTX A6000"} | ({"NVIDIA RTX A5000"} if m >= 30 else set()))
    assert rc == 0 and created == ["NVIDIA RTX A5000"]
    assert not any("Now also searching" in s for s in sent)


def test_escalates_to_rtx6000_after_waiting(monkeypatch):
    rc, created, sent = _run_with_stock(monkeypatch, lambda m: {"NVIDIA RTX A6000"})
    assert rc == 0 and created == ["NVIDIA RTX A6000"]
    assert any("Now also searching: RTX A6000" in s for s in sent)


def test_cheap_gpu_still_preferred_after_escalation(monkeypatch):
    rc, created, _ = _run_with_stock(
        monkeypatch, lambda m: {"NVIDIA RTX A6000", "NVIDIA RTX A4500"} if m >= 70 else set())
    assert rc == 0 and created == ["NVIDIA RTX A4500"]
