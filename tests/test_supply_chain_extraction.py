import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "discover_supply_chain",
    Path(__file__).resolve().parents[1] / "src" / "discover_supply_chain.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_supplier_and_vendor_header_variants_are_detected():
    assert MODULE.classify_relationship_table(["Supplier / Vendor Name", "Amount"]) == ("supplier", 0)
    assert MODULE.classify_relationship_table(["Name of principal suppliers", "Location"]) == ("supplier", 0)
    assert MODULE.classify_relationship_table(["Customer entity", "Share"]) == ("customer", 0)


def test_standalone_relationship_header_is_detected():
    assert MODULE.classify_relationship_table(["Supplier", "Annual spend"]) == ("supplier", 0)


def test_ambiguous_relationship_header_is_rejected():
    assert MODULE.classify_relationship_table(["Supplier Name", "Customer Name"]) == ("", None)


def test_narrative_extractor_handles_our_and_its_prefixes():
    supplier = MODULE.extract_named_relationship_mentions(
        "Our key suppliers include Acme Components and Bharat Metals."
    )
    customer = MODULE.extract_named_relationship_mentions(
        "Its major customers are Alpha Retail and Beta Stores."
    )
    assert ("supplier", "Acme Components", "Our key suppliers include Acme Components and Bharat Metals") in supplier
    assert any(kind == "customer" and name == "Alpha Retail" for kind, name, _ in customer)
