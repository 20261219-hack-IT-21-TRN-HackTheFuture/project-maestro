"""Scenario tests, headless. Run: python test_maestro.py"""
import night
import sim


def run(seconds, approve=None, command_at=1.0, lidar_fault_at=None, hand=None):
    s = sim.Maestro()
    for k in range(int(seconds * sim.CTRL_HZ)):
        if k == int(command_at * sim.CTRL_HZ):
            s.command("Maestro, check aisle four")
        if lidar_fault_at is not None and k == int(lidar_fault_at * sim.CTRL_HZ):
            s.fail_lidar(2.0)
        if hand is not None and k == int(hand[0] * sim.CTRL_HZ):
            s.hand(hand[1])
        open_drone = [a for a in s.alerts if a["status"] == "open" and a["kind"] == "drone"]
        if approve is not None and open_drone:
            s.decide(approve, open_drone[0]["id"])
        s.tick()
    return s


def msgs(s, who):
    return [e["msg"] for e in s.events if e["robot"] == who]


def x(s, k):
    return float(s.data.xpos[s.body[k]][0])


def test_worker_crossing_stop_and_resume():
    s = run(16)
    r = msgs(s, "amr_01")
    assert any("stop zone" in m for m in r), r
    assert any("resuming" in m for m in r), r
    assert s.min_clearance > 0.5, s.min_clearance  # never closer than 0.5 m to the person
    assert not s.alerts, "a crossing person must not wake the human"


def test_cable_one_alert_and_send_amr():
    s = run(32, approve=True)
    assert len(s.alerts) == 1 and s.alerts[0]["status"] == "approved"
    assert x(s, "drone") < 17.0, "drone must hold before the cable at x = 18"
    assert abs(x(s, "rover") - 18.0) < 0.1, x(s, "rover")
    assert s.robots["rover"]["state"] == "COMPLETED" and s.result is not None
    assert s.missed == 0


def test_decline_keeps_amr_mission():
    s = run(40, approve=False)
    assert s.alerts[0]["status"] == "declined"
    assert s.robots["rover"]["state"] == "COMPLETED" and x(s, "rover") > 29.5
    assert s.robots["drone"]["state"] == "HOLD"


def test_nothing_moves_without_a_command():
    s = run(5, command_at=99)
    assert abs(x(s, "rover")) < 0.01 and abs(x(s, "drone")) < 0.01


def test_lidar_fault_controlled_stop():
    s = run(8, lidar_fault_at=3.0)
    r = msgs(s, "amr_01")
    assert any("unavailable" in m for m in r) and any("restored" in m for m in r), r


def test_cobot_brief_hand_resumes_without_alert():
    s = run(6, command_at=99, hand=(1.0, 1.0))
    c = msgs(s, "cobot_04")
    assert any("contactless stop" in m for m in c) and any("safe local resume" in m for m in c), c
    assert s.robots["cobot"]["state"] == "GO" and not s.alerts


def test_cobot_persistent_hand_one_alert_and_locked_resume():
    s = run(10, command_at=99, hand=(1.0, 7.0))
    assert [a["kind"] for a in s.alerts] == ["cobot"] and s.robots["cobot"]["state"] == "WAITING_APPROVAL"
    s.hand(7.0)
    for _ in range(30):
        s.tick()
    assert not s.decide(True, s.alerts[0]["id"]), "resume must be refused while the hand is in the zone"
    for _ in range(9 * 30):
        s.tick()
    assert s.decide(True, s.alerts[0]["id"]) and s.robots["cobot"]["state"] == "GO"
    assert s.verify_audit()


def test_hand_stops_the_arm_at_every_cycle_phase():
    for start in range(1, 11):  # the pick-and-place cycle lasts 9.1 s
        s = run(start + 9, command_at=99, hand=(start, 7.0))
        assert [a["kind"] for a in s.alerts] == ["cobot"], (start, msgs(s, "cobot_04"))


def test_browser_gets_the_people_moving():
    s = sim.Maestro()
    s.trigger_worker()
    s.hand(5.0)
    before = {p[0]: p[1:4] for p in s.poses()}
    for _ in range(60):
        s.tick()
    after = {p[0]: p[1:4] for p in s.poses()}
    for k in ("worker", "hand", "operator"):
        assert before[s.body[k]] != after[s.body[k]], k


def test_audit_chain_detects_tampering():
    s = run(3)
    assert s.verify_audit()
    s.audit[1]["msg"] = "edited"
    assert not s.verify_audit()


def test_night_shift():
    a, b = night.run(nights=100, seed=7), night.run(nights=100, seed=7)
    assert a == b, "same seed must give the same nights"
    i = a["interruptions_per_shift"]
    assert i["maestro"] < i["naive_hazards_no_grouping"] < i["naive_every_sighting"]
    assert a["hazards"]["missed_by_grouping"] == 0
    assert a["hazards"]["alerted"] + a["hazards"]["missed_never_sensed"] == a["hazards"]["real"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
