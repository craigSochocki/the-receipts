from receipts.site.checks.runtime import sweep_complete_at_centre


def test_a_full_sweep_is_complete():
    assert sweep_complete_at_centre(434, 434)


def test_a_sweep_one_seat_short_at_its_centre_is_complete():
    assert sweep_complete_at_centre(433, 434)
    assert sweep_complete_at_centre(240, 241)


def test_a_sweep_short_by_more_than_the_tolerance_is_not_complete():
    assert not sweep_complete_at_centre(429, 434)
    assert not sweep_complete_at_centre(238, 241)


def test_a_half_sweep_is_not_complete():
    assert not sweep_complete_at_centre(216, 434)
