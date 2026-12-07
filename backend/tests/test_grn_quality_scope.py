"""Quality inspects raw materials only: which GRNs need Quality sign-off."""
from types import SimpleNamespace as NS
from app.services.grn_service import grn_needs_quality


def _grn(*items):
    return NS(lines=[NS(material_item=NS(item_code=c, category=cat)) for c, cat in items])


def test_raw_material_grn_needs_quality():
    assert grn_needs_quality(_grn(("FDY-RM-001", "RAW_MATERIALS"))) is True


def test_consumable_only_grn_skips_quality():
    assert grn_needs_quality(_grn(("FDY-CN-004", "Consumables"), ("MNT-BN-002", "Bolts & Nuts"))) is False


def test_mixed_grn_needs_quality():
    assert grn_needs_quality(_grn(("FDY-CN-004", "Consumables"), ("FDY-RM-001", "RAW_MATERIALS"))) is True


def test_unclassified_item_stays_gated():
    assert grn_needs_quality(_grn(("FDY-XX-001", "Misc"))) is True
