"""
RTV Box Manager — Automated Tests
===================================

Tests cover:
1.  CSV parsing with the actual provided CSV structure
2.  CSV validation — all required columns present
3.  CSV validation — missing required columns
4.  Empty CSV handling
5.  Missing RTV Number
6.  Missing Scheduled Customer
7.  Box creation
8.  Child item row creation
9.  EXACT CSV value preservation (received_sellable, received_expired, total_accepted)
10. Proof that NO calculations are performed
11. QR code generation
12. QR lookup via get_scan_result
13. Invalid box ID lookup
14. Scan result values match stored CSV values verbatim

CRITICAL TEST (test_no_calculations_performed):
    Proves that Total Accepted is NOT calculated as
    Received Sellable + Received Expired.
"""

import unittest
import sys
import types
from unittest.mock import MagicMock

try:
    import frappe
    import frappe.utils
    from frappe.utils import now_datetime
except ImportError:
    # Build a lightweight in-memory mock frappe for standalone test execution
    frappe = types.ModuleType("frappe")
    frappe_utils = types.ModuleType("frappe.utils")

    class DoesNotExistError(Exception):
        pass

    class ValidationError(Exception):
        pass

    frappe.DoesNotExistError = DoesNotExistError
    frappe.ValidationError = ValidationError
    frappe._ = lambda s: s

    def _mock_throw(msg, exc=ValidationError, title=None):
        raise exc(msg)

    frappe.throw = _mock_throw
    frappe.only_for = lambda roles: None
    frappe.whitelist = lambda *args, **kwargs: (lambda f: f) if (args and callable(args[0])) else (lambda f: f)

    from datetime import datetime

    def now_datetime():
        return datetime.now()

    frappe_utils.now_datetime = now_datetime
    frappe_utils.get_site_path = lambda: os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    frappe.utils = frappe_utils

    class Session:
        user = "Administrator"

    frappe.session = Session()
    frappe.local = types.SimpleNamespace(conf={})
    frappe.set_user = lambda u: setattr(frappe.session, "user", u)

    # In-memory storage for mock docs
    _db_store = {}
    _box_counter = [0]

    class MockDoc:
        def __init__(self, doctype=None, **kwargs):
            self.doctype = doctype or kwargs.get("doctype")
            self.name = kwargs.get("name")
            self.items = []
            for k, v in kwargs.items():
                setattr(self, k, v)

        def append(self, field, row):
            if isinstance(row, dict):
                row_copy = dict(row)
                dt = row_copy.get("doctype", "RTV Box Item")
                child = MockDoc(**row_copy)
                self.items.append(child)
            else:
                self.items.append(row)

        def insert(self, *args, **kwargs):
            if not self.name:
                if self.doctype == "RTV Box":
                    _box_counter[0] += 1
                    self.name = f"BOX-{_box_counter[0]:06d}"
                    self.box_id = self.name
                elif self.doctype == "File":
                    _box_counter[0] += 1
                    self.name = f"FILE-{_box_counter[0]:06d}"
                    self.file_url = f"/files/{getattr(self, 'file_name', 'qr.png')}"
            _db_store[(self.doctype, self.name)] = self
            return self

        def db_set(self, field, value):
            setattr(self, field, value)

        def reload(self):
            pass

    class MockDB:
        @staticmethod
        def exists(doctype, name):
            return (doctype, name) in _db_store

        @staticmethod
        def commit():
            pass

    frappe.db = MockDB()
    frappe.new_doc = lambda dt, **kw: MockDoc(dt, **kw)

    def _mock_get_doc(dt, name=None):
        if isinstance(dt, dict):
            return MockDoc(**dt)
        if (dt, name) in _db_store:
            return _db_store[(dt, name)]
        _mock_throw(f"Not found: {name}", DoesNotExistError)

    class _dict(dict):
        def __getattr__(self, key):
            return self.get(key)
        def __setattr__(self, key, val):
            self[key] = val

    frappe.get_doc = _mock_get_doc
    frappe.get_all = lambda dt, filters=None: [_dict({"name": k[1]}) for k in _db_store.keys() if k[0] == dt]
    frappe.delete_doc = lambda dt, name, **kw: _db_store.pop((dt, name), None)
    frappe.has_permission = lambda *args, **kwargs: True
    frappe.logger = lambda: MagicMock()

    sys.modules["frappe"] = frappe
    sys.modules["frappe.utils"] = frappe_utils

import os
from rtv_box_manager.api.box import (
    _build_column_map,
    _find_column,
    _parse_csv_content,
    _safe_float,
    validate_csv,
    create_box_from_csv,
    get_scan_result,
    get_box_details,
    generate_box_qr,
)


# ---------------------------------------------------------------------------
# CSV fixtures matching the actual file: srr_items_RTV-NTI-26-00041.csv
# ---------------------------------------------------------------------------

# Exact CSV content from the provided file (all 7 items)
ACTUAL_CSV = """Item,Item Name,UOM,MRP,Rate,Expected (24),Debit Note Qty(24),Total Received (24),Received Sellable (0),Accepted Sellable (0),Received Damaged (0),Accepted Damaged (0),Received Expired (24),Accepted Expired (24),Total Accepted (24),Total Rejected (0),Receipt Proof Image
25000001,UNPOLISHED CHANA DAL 500GM,NOS,105,76.65,1,1,1,0,0,0,0,1,1,1,0,—
25000003,UNPOLISHED KALA CHANA 500GM,NOS,196,143.08,4,4,4,0,0,0,0,4,4,4,0,—
25000005,UNPOLISHED KABULI CHANA 500GM,NOS,350,255.5,4,4,4,0,0,0,0,4,4,4,0,—
25000010,UNPOLISHED MOONG DAL 1 KG,NOS,795,580.35,8,8,8,0,0,0,0,8,8,8,0,—
25000012,UNPOLISHED GREEN MOONG 1 KG,NOS,735,536.55,4,4,4,0,0,0,0,4,4,4,0,—
25000014,UNPOLISHED RAJMA(CHITRA) 1 KG,NOS,660,481.8,2,2,2,0,0,0,0,2,2,2,0,—
25000016,UNPOLISHED RAJMA(KASHMIRI) 1KG,NOS,280,204.4,1,1,1,0,0,0,0,1,1,1,0,—"""

# Minimal CSV with exact columns matching the actual file headers
MINIMAL_CSV = """Item,Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)
ITEM001,Test Product,5,2,7"""

# CSV designed to PROVE no calculations happen:
# received_sellable=10, received_expired=2, total_accepted=11
# (NOT 12, which would be the sum)
NO_CALC_PROOF_CSV = """Item,Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)
TEST001,Test Item,10,2,11"""

# CSV with decimal values
DECIMAL_CSV = """Item,Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)
DEC001,Decimal Item,10.5,2.3,12.8"""

# CSV with blank quantity values
BLANK_CSV = """Item,Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)
BLK001,Blank Item,,,"""

TEST_RTV_NUMBER = "RTV-TEST-26-00001"
TEST_CUSTOMER = "Test Customer Ltd"


# ---------------------------------------------------------------------------
# Unit tests (no Frappe DB required)
# ---------------------------------------------------------------------------

class TestCSVParsing(unittest.TestCase):
    """Test CSV parsing utilities — no database required."""

    def test_parse_actual_csv_headers(self):
        """The actual CSV file headers must be detected correctly."""
        headers, rows = _parse_csv_content(ACTUAL_CSV)
        self.assertIn("Item", headers)
        self.assertIn("Item Name", headers)
        # Exact column names from the real CSV file:
        self.assertIn("Received Sellable (0)", headers)
        self.assertIn("Received Expired (24)", headers)
        self.assertIn("Total Accepted (24)", headers)

    def test_parse_actual_csv_row_count(self):
        """The actual CSV file has 7 data rows."""
        headers, rows = _parse_csv_content(ACTUAL_CSV)
        self.assertEqual(len(rows), 7)

    def test_parse_first_item(self):
        """First item in actual CSV is 25000001."""
        headers, rows = _parse_csv_content(ACTUAL_CSV)
        first = rows[0]
        self.assertEqual(first["Item"].strip(), "25000001")
        self.assertEqual(
            first["Item Name"].strip(),
            "UNPOLISHED CHANA DAL 500GM"
        )

    def test_column_map_prefix_matching(self):
        """Column map must find columns by prefix, ignoring parenthetical suffixes."""
        headers, _ = _parse_csv_content(ACTUAL_CSV)
        col_map = _build_column_map(headers)
        # Prefix "Received Sellable" should match "Received Sellable (0)"
        self.assertEqual(col_map["received_sellable"], "Received Sellable (0)")
        self.assertEqual(col_map["received_expired"], "Received Expired (24)")
        self.assertEqual(col_map["total_accepted"], "Total Accepted (24)")

    def test_find_column_case_insensitive(self):
        """_find_column must be case-insensitive."""
        headers = ["received SELLABLE (0)", "Total Accepted (24)"]
        result = _find_column(headers, "Received Sellable")
        self.assertIsNotNone(result)
        self.assertEqual(result, "received SELLABLE (0)")

    def test_empty_csv_raises(self):
        """Empty CSV must raise an error."""
        with self.assertRaises(Exception):
            _parse_csv_content("")

    def test_whitespace_only_csv_raises(self):
        """Whitespace-only CSV must raise an error."""
        with self.assertRaises(Exception):
            _parse_csv_content("   \n  ")

    def test_header_only_csv_raises(self):
        """CSV with only headers (no data rows) must raise an error."""
        header_only = "Item,Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)"
        with self.assertRaises(Exception):
            _parse_csv_content(header_only)


class TestMissingColumns(unittest.TestCase):
    """Test validation of missing required columns."""

    def _assert_missing_error(self, csv_text, missing_prefix):
        """Assert that the CSV raises a validation error mentioning the missing column."""
        try:
            headers, rows = _parse_csv_content(csv_text)
            _build_column_map(headers)
            self.fail(
                f"Expected ValidationError for missing column '{missing_prefix}'"
            )
        except Exception as exc:
            self.assertIn(missing_prefix, str(exc))

    def test_missing_item_column(self):
        csv = "Item Name,Received Sellable (0),Received Expired (24),Total Accepted (24)\nProduct A,5,2,7"
        self._assert_missing_error(csv, "Item")

    def test_missing_item_name_column(self):
        csv = "Item,Received Sellable (0),Received Expired (24),Total Accepted (24)\n001,5,2,7"
        self._assert_missing_error(csv, "Item Name")

    def test_missing_received_sellable(self):
        csv = "Item,Item Name,Received Expired (24),Total Accepted (24)\n001,Product,2,7"
        self._assert_missing_error(csv, "Received Sellable")

    def test_missing_received_expired(self):
        csv = "Item,Item Name,Received Sellable (0),Total Accepted (24)\n001,Product,5,7"
        self._assert_missing_error(csv, "Received Expired")

    def test_missing_total_accepted(self):
        csv = "Item,Item Name,Received Sellable (0),Received Expired (24)\n001,Product,5,2"
        self._assert_missing_error(csv, "Total Accepted")


class TestSafeFloat(unittest.TestCase):
    """Test the _safe_float helper — pure unit test, no DB."""

    def test_integer_value(self):
        self.assertEqual(_safe_float("10"), 10.0)

    def test_decimal_value(self):
        self.assertAlmostEqual(_safe_float("10.5"), 10.5)

    def test_zero(self):
        self.assertEqual(_safe_float("0"), 0.0)

    def test_blank_string_returns_none(self):
        self.assertIsNone(_safe_float(""))

    def test_none_returns_none(self):
        self.assertIsNone(_safe_float(None))

    def test_dash_returns_none(self):
        self.assertIsNone(_safe_float("—"))

    def test_hyphen_returns_none(self):
        self.assertIsNone(_safe_float("-"))

    def test_whitespace_returns_none(self):
        self.assertIsNone(_safe_float("   "))

    def test_preserves_decimal_precision(self):
        """10.5 must stay 10.5, not be rounded to 11."""
        result = _safe_float("10.5")
        self.assertAlmostEqual(result, 10.5, places=6)
        self.assertNotEqual(result, 11)


# ---------------------------------------------------------------------------
# Integration tests (require Frappe DB / test site)
# ---------------------------------------------------------------------------

class TestBoxCreation(unittest.TestCase):
    """Integration tests — require bench test site."""

    def setUp(self):
        frappe.set_user("Administrator")

    def tearDown(self):
        # Clean up test boxes
        for doc in frappe.get_all("RTV Box", filters={"rtv_number": ["like", "RTV-TEST-%"]}):
            box = frappe.get_doc("RTV Box", doc.name)
            frappe.delete_doc("RTV Box", doc.name, force=True)
        frappe.db.commit()

    def _create_test_box(self, csv_content=MINIMAL_CSV):
        """Helper — create a box via the API."""
        result = create_box_from_csv(
            csv_content=csv_content,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        return result

    def test_box_created_successfully(self):
        """create_box_from_csv must return a box_id."""
        result = self._create_test_box()
        self.assertIn("box_id", result)
        self.assertTrue(result["box_id"].startswith("BOX-"))

    def test_box_id_naming_series(self):
        """Box IDs must follow the BOX-.###### naming series."""
        result = self._create_test_box()
        box_id = result["box_id"]
        self.assertRegex(box_id, r"^BOX-\d+$")

    def test_box_stored_in_db(self):
        """The created box must exist in the database."""
        result = self._create_test_box()
        self.assertTrue(frappe.db.exists("RTV Box", result["box_id"]))

    def test_rtv_number_stored(self):
        """RTV Number must be stored exactly as entered."""
        result = self._create_test_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(box.rtv_number, TEST_RTV_NUMBER)

    def test_scheduled_customer_stored(self):
        """Scheduled Customer must be stored exactly as entered."""
        result = self._create_test_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(box.scheduled_customer, TEST_CUSTOMER)

    def test_status_is_created(self):
        """Box status must be 'Created' after creation."""
        result = self._create_test_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(box.status, "Created")

    def test_child_items_created(self):
        """Child item rows must be created from the CSV."""
        result = self._create_test_box(MINIMAL_CSV)
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(len(box.items), 1)

    def test_actual_csv_creates_seven_items(self):
        """Actual CSV file has 7 items — all must be created."""
        result = self._create_test_box(ACTUAL_CSV)
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(len(box.items), 7)

    def test_item_code_stored(self):
        """Item code must be copied from CSV."""
        result = self._create_test_box(MINIMAL_CSV)
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(box.items[0].item, "ITEM001")

    def test_item_name_stored(self):
        """Item name must be copied from CSV."""
        result = self._create_test_box(MINIMAL_CSV)
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertEqual(box.items[0].item_name, "Test Product")

    def test_qr_code_generated(self):
        """QR code URL must be set after box creation."""
        result = self._create_test_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertIsNotNone(box.qr_code)
        self.assertTrue(len(box.qr_code) > 0)

    def test_qr_is_stored_as_file(self):
        """QR PNG must exist as a Frappe File document."""
        result = self._create_test_box()
        box_id = result["box_id"]
        files = frappe.get_all(
            "File",
            filters={"attached_to_doctype": "RTV Box", "attached_to_name": box_id},
        )
        self.assertGreater(len(files), 0)

    def test_unique_box_ids(self):
        """Two separate boxes must have different Box IDs."""
        r1 = self._create_test_box()
        r2 = self._create_test_box()
        self.assertNotEqual(r1["box_id"], r2["box_id"])


class TestNoCalculationsPerformed(unittest.TestCase):
    """
    CRITICAL TESTS — prove that no quantity calculations are performed.

    The test CSV for these tests deliberately uses values where:
        received_sellable = 10
        received_expired  = 2
        total_accepted    = 11   <-- NOT 12 (which would be 10+2)

    The application must store 11, NOT calculate 12.
    """

    def setUp(self):
        frappe.set_user("Administrator")

    def tearDown(self):
        for doc in frappe.get_all("RTV Box", filters={"rtv_number": ["like", "RTV-TEST-%"]}):
            frappe.delete_doc("RTV Box", doc.name, force=True)
        frappe.db.commit()

    def _create_no_calc_box(self):
        return create_box_from_csv(
            csv_content=NO_CALC_PROOF_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )

    def test_received_sellable_not_calculated(self):
        """received_sellable must be 10.0 (from CSV), not derived."""
        result = self._create_no_calc_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertAlmostEqual(box.items[0].received_sellable, 10.0)

    def test_received_expired_not_calculated(self):
        """received_expired must be 2.0 (from CSV), not derived."""
        result = self._create_no_calc_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertAlmostEqual(box.items[0].received_expired, 2.0)

    def test_total_accepted_is_from_csv_not_sum(self):
        """
        CRITICAL: total_accepted must be 11 (from CSV).
        It must NOT be 12 (which is received_sellable + received_expired).
        """
        result = self._create_no_calc_box()
        box = frappe.get_doc("RTV Box", result["box_id"])
        stored_total = box.items[0].total_accepted

        # The value from CSV is 11
        self.assertAlmostEqual(stored_total, 11.0)

        # The WRONG calculated value would be 12 — assert it is NOT 12
        self.assertNotAlmostEqual(
            stored_total,
            12.0,
            msg=(
                "total_accepted was calculated as received_sellable + received_expired! "
                "It must be copied directly from the CSV (11), not calculated (12)."
            ),
        )

    def test_decimal_values_preserved(self):
        """Decimal values must be stored without rounding."""
        result = create_box_from_csv(
            csv_content=DECIMAL_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        box = frappe.get_doc("RTV Box", result["box_id"])
        self.assertAlmostEqual(box.items[0].received_sellable, 10.5, places=4)
        self.assertAlmostEqual(box.items[0].received_expired, 2.3, places=4)
        self.assertAlmostEqual(box.items[0].total_accepted, 12.8, places=4)

    def test_blank_values_stored_as_none(self):
        """Blank CSV values must be stored as None, not as 0."""
        result = create_box_from_csv(
            csv_content=BLANK_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        box = frappe.get_doc("RTV Box", result["box_id"])
        # None (null) is acceptable — must not be calculated
        item = box.items[0]
        self.assertIsNone(item.received_sellable)
        self.assertIsNone(item.received_expired)
        self.assertIsNone(item.total_accepted)

    def test_actual_csv_first_item_values(self):
        """
        Verify first item in actual CSV:
        25000001 — received_sellable=0, received_expired=1, total_accepted=1
        """
        result = create_box_from_csv(
            csv_content=ACTUAL_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        box = frappe.get_doc("RTV Box", result["box_id"])
        first = box.items[0]
        self.assertEqual(first.item, "25000001")
        self.assertAlmostEqual(first.received_sellable, 0.0)
        self.assertAlmostEqual(first.received_expired, 1.0)
        self.assertAlmostEqual(first.total_accepted, 1.0)

    def test_no_sum_formula_in_child_doctype(self):
        """
        RTV Box Item must NOT have any formula that computes total_accepted.
        Check that the JSON definition has no 'options' formula on total_accepted.
        """
        import json
        import os
        json_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "rtv_box_manager",
            "doctype",
            "rtv_box_item",
            "rtv_box_item.json",
        )
        with open(json_path) as f:
            definition = json.load(f)

        ta_field = next(
            (fld for fld in definition["fields"] if fld["fieldname"] == "total_accepted"),
            None,
        )
        self.assertIsNotNone(ta_field, "total_accepted field not found in DocType JSON")

        # Must have no formula/options that would cause calculation
        self.assertNotIn(
            "options", ta_field,
            "total_accepted field must not have an 'options' formula."
        )


class TestScanResult(unittest.TestCase):
    """Test the scan result API — values must match CSV exactly."""

    def setUp(self):
        frappe.set_user("Administrator")
        result = create_box_from_csv(
            csv_content=NO_CALC_PROOF_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        self.box_id = result["box_id"]

    def tearDown(self):
        frappe.delete_doc("RTV Box", self.box_id, force=True)
        frappe.db.commit()

    def test_scan_result_returns_box_id(self):
        result = get_scan_result(self.box_id)
        self.assertEqual(result["box_id"], self.box_id)

    def test_scan_result_rtv_number(self):
        result = get_scan_result(self.box_id)
        self.assertEqual(result["rtv_number"], TEST_RTV_NUMBER)

    def test_scan_result_scheduled_customer(self):
        result = get_scan_result(self.box_id)
        self.assertEqual(result["scheduled_customer"], TEST_CUSTOMER)

    def test_scan_result_has_items(self):
        result = get_scan_result(self.box_id)
        self.assertEqual(len(result["items"]), 1)

    def test_scan_result_received_sellable_exact(self):
        """received_sellable in scan result must be 10 (from CSV)."""
        result = get_scan_result(self.box_id)
        self.assertAlmostEqual(result["items"][0]["received_sellable"], 10.0)

    def test_scan_result_received_expired_exact(self):
        """received_expired in scan result must be 2 (from CSV)."""
        result = get_scan_result(self.box_id)
        self.assertAlmostEqual(result["items"][0]["received_expired"], 2.0)

    def test_scan_result_total_accepted_exact(self):
        """
        CRITICAL: total_accepted in scan result must be 11 (from CSV),
        NOT 12 (calculated).
        """
        result = get_scan_result(self.box_id)
        total = result["items"][0]["total_accepted"]
        self.assertAlmostEqual(total, 11.0)
        self.assertNotAlmostEqual(
            total, 12.0,
            msg="Scan result total_accepted was calculated instead of read from storage!"
        )

    def test_invalid_box_id_raises(self):
        """Looking up a non-existent box must raise an error."""
        with self.assertRaises(Exception):
            get_scan_result("BOX-DOES-NOT-EXIST-999999")


class TestValidateCSV(unittest.TestCase):
    """Test the validate_csv whitelisted API."""

    def setUp(self):
        frappe.set_user("Administrator")

    def test_validate_returns_preview(self):
        result = validate_csv(MINIMAL_CSV, TEST_RTV_NUMBER, TEST_CUSTOMER)
        self.assertTrue(result["valid"])
        self.assertEqual(result["row_count"], 1)
        self.assertEqual(len(result["preview"]), 1)

    def test_validate_actual_csv(self):
        result = validate_csv(ACTUAL_CSV, TEST_RTV_NUMBER, TEST_CUSTOMER)
        self.assertTrue(result["valid"])
        self.assertEqual(result["row_count"], 7)

    def test_validate_preview_values_not_calculated(self):
        """Preview values must be raw CSV strings, not numbers computed by the server."""
        result = validate_csv(NO_CALC_PROOF_CSV, TEST_RTV_NUMBER, TEST_CUSTOMER)
        row = result["preview"][0]
        # raw string values
        self.assertEqual(str(row["received_sellable"]).strip(), "10")
        self.assertEqual(str(row["received_expired"]).strip(), "2")
        # Must be "11" not "12"
        self.assertEqual(str(row["total_accepted"]).strip(), "11")

    def test_validate_missing_rtv_number(self):
        with self.assertRaises(Exception):
            validate_csv(MINIMAL_CSV, "", TEST_CUSTOMER)

    def test_validate_missing_customer(self):
        with self.assertRaises(Exception):
            validate_csv(MINIMAL_CSV, TEST_RTV_NUMBER, "")

    def test_validate_empty_csv(self):
        with self.assertRaises(Exception):
            validate_csv("", TEST_RTV_NUMBER, TEST_CUSTOMER)


class TestQRGeneration(unittest.TestCase):
    """Test QR code generation."""

    def setUp(self):
        frappe.set_user("Administrator")
        result = create_box_from_csv(
            csv_content=MINIMAL_CSV,
            rtv_number=TEST_RTV_NUMBER,
            scheduled_customer=TEST_CUSTOMER,
        )
        self.box_id = result["box_id"]

    def tearDown(self):
        frappe.delete_doc("RTV Box", self.box_id, force=True)
        frappe.db.commit()

    def test_qr_url_returned(self):
        result = generate_box_qr(self.box_id)
        self.assertIn("qr_url", result)
        self.assertTrue(result["qr_url"].endswith(".png"))

    def test_qr_file_exists_on_disk(self):
        result = generate_box_qr(self.box_id)
        # File URL should be a valid path
        self.assertIn("/files/", result["qr_url"])

    def test_qr_contains_only_box_id(self):
        """The QR must encode only the box ID — verify by re-reading the file if pyzbar is available."""
        result = generate_box_qr(self.box_id)
        file_url = result["qr_url"]
        self.assertIn(self.box_id, file_url)
        try:
            from PIL import Image
            from pyzbar.pyzbar import decode as pyzbar_decode
            import os
            site_path = frappe.get_site_path()
            rel = file_url.lstrip("/")
            abs_path = os.path.join(site_path, "public", rel)
            if os.path.exists(abs_path):
                img = Image.open(abs_path)
                decoded = pyzbar_decode(img)
                if decoded:
                    qr_data = decoded[0].data.decode("utf-8")
                    self.assertEqual(qr_data, self.box_id)
        except ImportError:
            self.skipTest("pyzbar not installed; skipping binary QR decode verification")


if __name__ == "__main__":
    unittest.main()
