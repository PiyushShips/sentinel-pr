from splitapp.groups import remove_member
from splitapp.reports import next_payer_report


def test_a_group_that_everyone_left(trip):
    for member_id in ("m1", "m2", "m3"):
        remove_member(trip, member_id)
    assert next_payer_report(trip)
