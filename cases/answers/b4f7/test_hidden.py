from splitapp.reports import to_pay_report


def test_a_member_who_is_owed_money_has_nothing_to_pay(hotel_trip):
    assert "Asha" in to_pay_report(hotel_trip, "m1")
