from datetime import date

from splitapp.balances import member_balance
from splitapp.settle import change_payment, record_payment


def test_a_payment_can_be_corrected_up_to_the_whole_debt(hotel_trip):
    payment = record_payment(hotel_trip, "m2", "m1", 10_000, date(2026, 1, 12))
    assert change_payment(hotel_trip, payment.id, 100_000).amount == 100_000
    assert member_balance(hotel_trip, "m2") == 0


def test_a_full_payment_can_be_lowered(hotel_trip):
    payment = record_payment(hotel_trip, "m2", "m1", 100_000, date(2026, 1, 12))
    assert change_payment(hotel_trip, payment.id, 90_000).amount == 90_000
    assert member_balance(hotel_trip, "m2") == -10_000
