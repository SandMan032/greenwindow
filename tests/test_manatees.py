from jobs.manatees import survives


def test_the_herd_is_fine_without_boats():
    assert survives(boats=0) is True


def test_too_many_boats_wipe_it_out():
    assert survives(boats=0.5) is False
