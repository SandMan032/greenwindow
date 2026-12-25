from greenwindow.grid import net_demand, worker_limit


def test_net_demand():
    assert net_demand(230, 85, 5) == 140


def test_worker_limit_halfway():
    assert worker_limit(180, 140, 220) == 10


def test_worker_limit_fairly_quiet():
    assert worker_limit(160, 140, 220) == 15


def test_worker_limit_very_busy():
    assert worker_limit(250, 140, 220) == 0


def test_worker_limit_very_quiet():
    assert worker_limit(100, 140, 220) == 20


def test_worker_limit_is_a_whole_number():
    assert worker_limit(181, 140, 220) == 10
