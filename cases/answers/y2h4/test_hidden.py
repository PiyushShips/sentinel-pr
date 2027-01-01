from datetime import date

from splitapp.settle import delete_payments_on, record_payment


def test_every_payment_of_the_day_is_deleted(hotel_trip):
    day = date(2026, 1, 12)
    record_payment(hotel_trip, "m2", "m1", 100_000, day)
    record_payment(hotel_trip, "m3", "m1", 100_000, day)
    assert len(delete_payments_on(hotel_trip, day)) == 2
    assert hotel_trip.payments == []
