"""LIVE-DOC:START — alvs-feedlot-campo live-doc; see [[adr-17-live-doc-backlinks]]
Docs: [[BACKEND]]
LIVE-DOC:END"""

"""The per-weighing growth series, its mortality attribution, and cost buckets.

The point under test throughout is the boundary between what is MEASURED and what
is ESTIMATED. The mortality block may explain a head-count drop; it may never
repair one — `adg` and `kilos_gained` stay measured-only ([[adr-29-metrics-derivation]]
rule 2, [[adr-28-animal-lifecycle-and-sanitary]] decision 2).
"""

from decimal import Decimal

import pytest

from apps.clients.models import Client
from apps.feed.models import FeedType
from apps.feed.services import register_feeding
from apps.livestock.services import create_lot_intake, register_death, register_weighing
from apps.metrics import services

pytestmark = pytest.mark.django_db


def _client(name="La Esperanza"):
    return Client.objects.create(name=name, kind=Client.Kind.BOARDING)


def _lot(client, code="L-01", head=10, kg="3000"):
    create_lot_intake(
        client=client, date="2026-01-10", code=code, head_count=head, total_weight=kg
    )
    return client.lots.get(code=code)


def _only_lot_target(report):
    return next(t for t in report["targets"] if t["kind"] == "lot")


# --- the series itself -------------------------------------------------------

def test_series_returns_one_point_per_weighing_with_head_count():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_weighing(lot=lot, date="2026-03-03", weight="3300", head_count=10)

    target = _only_lot_target(services.growth_series_report(client=client))

    assert [p["head_count"] for p in target["points"]] == [10, 10]
    assert [p["weight_per_head"] for p in target["points"]] == [Decimal("300"), Decimal("330")]
    # 30 kg/head over 30 days.
    assert target["points"][1]["adg"] == Decimal("1")


def test_lot_filter_narrows_to_one_lot_and_drops_animals():
    client = _client()
    kept = _lot(client, "L-01")
    _lot(client, "L-02")
    register_weighing(lot=kept, date="2026-02-01", weight="3000", head_count=10)

    report = services.growth_series_report(client=client, lot=kept)

    assert [t["code"] for t in report["targets"]] == ["L-01"]


def test_period_bounds_cut_the_series():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_weighing(lot=lot, date="2026-06-01", weight="3600", head_count=10)

    target = _only_lot_target(
        services.growth_series_report(
            client=client, start=__import__("datetime").date(2026, 5, 1), end=None
        )
    )
    assert [str(p["date"]) for p in target["points"]] == ["2026-06-01"]


# --- mortality attribution ---------------------------------------------------

def test_death_carrying_its_own_weight_is_recorded_not_estimated():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_death(lot=lot, date="2026-02-15", head_count=1, weight="310")
    register_weighing(lot=lot, date="2026-03-03", weight="2970", head_count=9)

    point = _only_lot_target(services.growth_series_report(client=client))["points"][1]

    assert point["mortality"]["basis"] == "recorded"
    assert point["mortality"]["recorded_kg"] == Decimal("310")
    assert point["mortality"]["estimated_kg"] == Decimal("0")
    assert point["mortality"]["lost_kg"] == Decimal("310")


def test_death_without_weight_is_estimated_from_the_previous_reading():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_death(lot=lot, date="2026-02-15", head_count=2)  # no weight recorded
    register_weighing(lot=lot, date="2026-03-03", weight="2640", head_count=8)

    point = _only_lot_target(services.growth_series_report(client=client))["points"][1]

    assert point["mortality"]["basis"] == "estimated"
    # 2 head × 300 kg/head at the previous reading.
    assert point["mortality"]["estimated_kg"] == Decimal("600")
    assert point["mortality"]["dead_head"] == 2


def test_mixed_bases_are_reported_separately_never_merged():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_death(lot=lot, date="2026-02-10", head_count=1, weight="290")
    register_death(lot=lot, date="2026-02-20", head_count=1)
    register_weighing(lot=lot, date="2026-03-03", weight="2640", head_count=8)

    m = _only_lot_target(services.growth_series_report(client=client))["points"][1]["mortality"]

    assert m["basis"] == "mixed"
    assert m["recorded_kg"] == Decimal("290")
    assert m["estimated_kg"] == Decimal("300")
    assert m["lost_kg"] == Decimal("590")


def test_the_estimate_never_repairs_adg_or_kilos_gained():
    """The whole point: explaining a drop is not the same as measuring growth."""
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_death(lot=lot, date="2026-02-15", head_count=2)
    register_weighing(lot=lot, date="2026-03-03", weight="2640", head_count=8)

    target = _only_lot_target(services.growth_series_report(client=client))
    point = target["points"][1]

    assert point["mortality"]["estimated_kg"] == Decimal("600")
    # ...and yet the segment is still refused, exactly as before.
    assert point["adg"] is None
    assert point["not_calculable"] == "head_count_changed"
    assert target["kilos_gained"] == Decimal("0")
    assert target["segments_skipped"] == 1


def test_no_deaths_means_no_mortality_block_not_a_zeroed_one():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    register_weighing(lot=lot, date="2026-03-03", weight="3300", head_count=10)

    point = _only_lot_target(services.growth_series_report(client=client))["points"][1]
    assert point["mortality"] is None


# --- cost buckets ------------------------------------------------------------

def _feed(client, lot, date, qty="100", price="10"):
    feed_type = FeedType.objects.get_or_create(name="Maíz", defaults={"unit": "kg"})[0]
    register_feeding(
        client=client, lot=lot, date=date, feed_type=feed_type,
        quantity=Decimal(qty), unit_price=Decimal(price), origin="own_stock",
    )


def test_week_bucket_is_the_sum_of_its_days_and_nothing_else():
    client = _client()
    lot = _lot(client)
    _feed(client, lot, "2026-02-02")   # Monday
    _feed(client, lot, "2026-02-05")   # Thursday, same ISO week

    days = services.daily_cost(client=client)
    weeks = services.daily_cost(client=client, bucket="week")

    assert len(days) == 2 and len(weeks) == 1
    assert weeks[0]["date"].isoformat() == "2026-02-02"   # week starts Monday
    assert weeks[0]["total"] == sum(d["total"] for d in days)


def test_month_bucket_groups_by_first_of_month():
    client = _client()
    lot = _lot(client)
    _feed(client, lot, "2026-02-02")
    _feed(client, lot, "2026-02-27")
    _feed(client, lot, "2026-03-04")

    months = services.daily_cost(client=client, bucket="month")

    assert [m["date"].isoformat() for m in months] == ["2026-02-01", "2026-03-01"]


def test_an_unknown_bucket_falls_back_to_day_rather_than_failing():
    client = _client()
    _feed(client, _lot(client), "2026-02-02")
    assert services.daily_cost(client=client, bucket="fortnight")[0]["bucket"] == "day"


def test_lot_filter_excludes_other_lots_and_reports_the_unattributed():
    client = _client()
    mine = _lot(client, "L-01")
    other = _lot(client, "L-02")
    _feed(client, mine, "2026-02-02", qty="100", price="10")    # 1000, mine
    _feed(client, other, "2026-02-02", qty="50", price="10")    # 500, another lot

    rows = services.daily_cost(client=client, lot=mine)

    assert rows[0]["total"] == Decimal("1000")
    # The other lot's charge is attributed elsewhere — it is not "unattributed".
    assert rows[0]["unattributed"] == Decimal("0")


# --- per-lot conversion ------------------------------------------------------

def test_conversion_scopes_both_sides_of_the_ratio_to_the_lot():
    client = _client()
    mine = _lot(client, "L-01")
    other = _lot(client, "L-02")

    register_weighing(lot=mine, date="2026-02-01", weight="3000", head_count=10)
    register_weighing(lot=mine, date="2026-03-03", weight="3300", head_count=10)  # +300 kg
    _feed(client, mine, "2026-02-10", qty="1800")

    register_weighing(lot=other, date="2026-02-01", weight="3000", head_count=10)
    register_weighing(lot=other, date="2026-03-03", weight="3900", head_count=10)
    _feed(client, other, "2026-02-10", qty="9000")

    scoped = services.conversion(client=client, lot=mine)

    assert scoped["kilos_gained"] == Decimal("300")
    assert scoped["kilos_fed"] == Decimal("1800")
    assert scoped["conversion"] == Decimal("6")


def test_per_lot_conversion_keeps_the_null_contract():
    client = _client()
    lot = _lot(client)
    register_weighing(lot=lot, date="2026-02-01", weight="3000", head_count=10)
    # No second weighing: nothing measured, so nothing to divide by.
    result = services.conversion(client=client, lot=lot)

    assert result["conversion"] is None
    assert result["not_calculable"] == "no_measured_growth"
