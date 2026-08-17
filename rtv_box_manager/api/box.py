"""
RTV Box Manager — Box API
=========================

All server-side methods for CSV import, Box creation, QR generation, and scanning.

CRITICAL RULES (enforced here):
- CSV values are NEVER calculated or derived.
- received_sellable, received_expired, total_accepted are copied verbatim from CSV.
- No stock entries are created.
- No ERPNext inventory is modified.
- This module has NO dependency on any other custom Frappe app.
"""

import csv
import io
import os
import base64

import frappe
from frappe import _
from frappe.utils import now_datetime, get_site_path

# ---------------------------------------------------------------------------
# CSV column detection helpers
# ---------------------------------------------------------------------------

# Required CSV columns — matched by prefix so parenthetical suffixes are ignored.
# E.g.  "Received Sellable (0)"  matches  "Received Sellable"
REQUIRED_CSV_PREFIXES = {
    "item": "Item",
    "item_name": "Item Name",
    "received_sellable": "Received Sellable",
    "received_expired": "Received Expired",
    "total_accepted": "Total Accepted",
}


def _find_column(headers: list[str], prefix: str) -> str | None:
    """
    Return the first header whose stripped value starts with *prefix* (case-insensitive).
    Returns None if not found.
    """
    prefix_lower = prefix.strip().lower()
    for h in headers:
        if h.strip().lower().startswith(prefix_lower):
            return h
    return None


def _build_column_map(headers: list[str]) -> dict[str, str]:
    """
    Build a mapping:  field_key  ->  actual_csv_header_string
    Raises a user-friendly error for each missing required column.
    """
    col_map = {}
    missing = []
    for field_key, prefix in REQUIRED_CSV_PREFIXES.items():
        found = _find_column(headers, prefix)
        if found:
            col_map[field_key] = found
        else:
            missing.append(prefix)

    if missing:
        frappe.throw(
            _("Missing required CSV column(s): {0}").format(", ".join(missing)),
            title=_("CSV Validation Error"),
        )

    return col_map


def _parse_csv_content(csv_content: str) -> tuple[list[str], list[dict]]:
    """
    Parse a CSV string.  Returns (headers, rows).
    Each row in *rows* is a plain dict keyed by exact header string.
    Raises on empty or unparseable content.
    """
    if not csv_content or not csv_content.strip():
        frappe.throw(_("The CSV file is empty."), title=_("CSV Validation Error"))

    try:
        reader = csv.DictReader(io.StringIO(csv_content))
        headers = reader.fieldnames
        if not headers:
            frappe.throw(_("CSV has no headers."), title=_("CSV Validation Error"))

        rows = list(reader)
        if not rows:
            frappe.throw(
                _("The CSV file contains no data rows."),
                title=_("CSV Validation Error"),
            )

        return list(headers), rows
    except Exception as exc:
        if frappe.local.conf.get("developer_mode"):
            raise
        frappe.throw(
            _("Could not parse CSV: {0}").format(str(exc)),
            title=_("CSV Validation Error"),
        )


def _safe_float(value: str | None) -> float | None:
    """
    Convert a CSV cell value to float without any calculation.
    Returns None for blank/None values.
    Preserves the original precision.
    """
    if value is None:
        return None
    stripped = str(value).strip()
    if stripped == "" or stripped == "—" or stripped == "-":
        return None
    try:
        return float(stripped)
    except (ValueError, TypeError):
        return None


# ---------------------------------------------------------------------------
# Whitelisted API methods
# ---------------------------------------------------------------------------


@frappe.whitelist()
def validate_csv(csv_content: str, rtv_number: str, scheduled_customer: str) -> dict:
    """
    Validate the CSV content and user inputs.
    Returns a preview of parsed rows for display — values are NOT calculated.

    Args:
        csv_content:        Raw CSV text (string).
        rtv_number:         RTV Number entered by the user.
        scheduled_customer: Scheduled Customer entered by the user.

    Returns:
        {
            "valid": True,
            "row_count": <int>,
            "preview": [{"item": ..., "item_name": ..., "received_sellable": ...,
                          "received_expired": ..., "total_accepted": ...}, ...]
        }
    """
    frappe.only_for(["System Manager", "RTV Box Manager User"])

    errors = []

    if not rtv_number or not rtv_number.strip():
        errors.append(_("RTV Number is required."))
    if not scheduled_customer or not scheduled_customer.strip():
        errors.append(_("Scheduled Customer is required."))

    if errors:
        frappe.throw("<br>".join(errors), title=_("Validation Error"))

    headers, rows = _parse_csv_content(csv_content)
    col_map = _build_column_map(headers)

    preview = []
    for row in rows:
        item_val = row.get(col_map["item"], "").strip()
        # Skip completely blank rows
        if not item_val:
            continue

        preview.append(
            {
                "item": item_val,
                "item_name": row.get(col_map["item_name"], "").strip(),
                # Values stored VERBATIM — no calculation
                "received_sellable": row.get(col_map["received_sellable"], ""),
                "received_expired": row.get(col_map["received_expired"], ""),
                "total_accepted": row.get(col_map["total_accepted"], ""),
            }
        )

    return {
        "valid": True,
        "row_count": len(preview),
        "preview": preview,
    }


@frappe.whitelist()
def create_box_from_csv(
    csv_content: str,
    rtv_number: str,
    scheduled_customer: str,
    csv_filename: str = "",
) -> dict:
    """
    Create an RTV Box document from validated CSV data.

    Steps:
    1. Re-validate inputs (idempotency — only clicking "Create Box" should create it).
    2. Parse CSV.
    3. Create RTV Box with child RTV Box Item rows.
       - Values are copied DIRECTLY from CSV — no calculations.
    4. Generate QR code containing only the Box ID.
    5. Return the box_id.

    Args:
        csv_content:        Raw CSV text.
        rtv_number:         RTV Number entered by the user.
        scheduled_customer: Scheduled Customer entered by the user.
        csv_filename:       Optional original filename for storage.

    Returns:
        {"box_id": "BOX-000001", "qr_url": "/files/..."}
    """
    frappe.only_for(["System Manager", "RTV Box Manager User"])

    if not rtv_number or not rtv_number.strip():
        frappe.throw(_("RTV Number is required."))
    if not scheduled_customer or not scheduled_customer.strip():
        frappe.throw(_("Scheduled Customer is required."))

    headers, rows = _parse_csv_content(csv_content)
    col_map = _build_column_map(headers)

    # Build child item list — NO calculations performed here
    items = []
    for row in rows:
        item_val = row.get(col_map["item"], "").strip()
        if not item_val:
            continue

        # Read the raw string from CSV then convert to float/None
        raw_sellable = row.get(col_map["received_sellable"], "")
        raw_expired = row.get(col_map["received_expired"], "")
        raw_accepted = row.get(col_map["total_accepted"], "")

        items.append(
            {
                "doctype": "RTV Box Item",
                "item": item_val,
                "item_name": row.get(col_map["item_name"], "").strip(),
                # Stored directly from CSV — no formula, no derivation
                "received_sellable": _safe_float(raw_sellable),
                "received_expired": _safe_float(raw_expired),
                "total_accepted": _safe_float(raw_accepted),
            }
        )

    if not items:
        frappe.throw(
            _("No valid item rows found in the CSV."),
            title=_("CSV Error"),
        )

    # Create the RTV Box document
    box = frappe.new_doc("RTV Box")
    box.rtv_number = rtv_number.strip()
    box.scheduled_customer = scheduled_customer.strip()
    box.status = "Created"
    box.created_by_user = frappe.session.user
    box.created_on = now_datetime()

    for item_row in items:
        box.append("items", item_row)

    box.insert(ignore_permissions=False)
    # box_id is set in after_insert via db_set
    box.reload()

    # Generate QR code now that we have the box name
    qr_url = _generate_and_attach_qr(box.name)

    # Store QR URL
    box.db_set("qr_code", qr_url)

    frappe.db.commit()

    return {
        "box_id": box.name,
        "rtv_number": box.rtv_number,
        "scheduled_customer": box.scheduled_customer,
        "qr_url": qr_url,
    }


@frappe.whitelist()
def get_box_details(box_id: str) -> dict:
    """
    Return full details of an RTV Box.
    Values are returned exactly as stored — no calculations.
    """
    frappe.only_for(["System Manager", "RTV Box Manager User"])

    if not box_id:
        frappe.throw(_("Box ID is required."))

    if not frappe.db.exists("RTV Box", box_id):
        frappe.throw(_("Box not found: {0}").format(box_id), frappe.DoesNotExistError)

    box = frappe.get_doc("RTV Box", box_id)
    frappe.has_permission("RTV Box", doc=box, throw=True)

    items = []
    for row in box.items:
        items.append(
            {
                "item": row.item,
                "item_name": row.item_name,
                # Returned exactly as stored from CSV
                "received_sellable": row.received_sellable,
                "received_expired": row.received_expired,
                "total_accepted": row.total_accepted,
            }
        )

    return {
        "box_id": box.name,
        "rtv_number": box.rtv_number,
        "scheduled_customer": box.scheduled_customer,
        "status": box.status,
        "qr_code": box.qr_code,
        "created_by": box.created_by_user,
        "created_on": str(box.created_on) if box.created_on else None,
        "items": items,
    }


@frappe.whitelist()
def get_box_by_id(box_id: str) -> dict:
    """Alias for get_box_details."""
    return get_box_details(box_id)


@frappe.whitelist(allow_guest=False)
def get_scan_result(box_id: str) -> dict:
    """
    API called when a QR code is scanned or a Box ID is looked up.
    Returns only the data needed for display.
    Values are returned VERBATIM — absolutely no calculations.

    Args:
        box_id: The Box ID encoded in the QR code (e.g. "BOX-000001").

    Returns:
        {
            "box_id": "BOX-000001",
            "rtv_number": "...",
            "scheduled_customer": "...",
            "items": [{"item": ..., "item_name": ...,
                        "received_sellable": ...,
                        "received_expired": ...,
                        "total_accepted": ...}]
        }
    """
    if not box_id:
        frappe.throw(_("Box ID is required."))

    box_id = box_id.strip()

    if not frappe.db.exists("RTV Box", box_id):
        frappe.throw(
            _("Box not found: {0}").format(box_id),
            frappe.DoesNotExistError,
            title=_("Box Not Found"),
        )

    box = frappe.get_doc("RTV Box", box_id)
    frappe.has_permission("RTV Box", doc=box, throw=True)

    items = []
    for row in box.items:
        items.append(
            {
                "item": row.item,
                "item_name": row.item_name,
                # These three values are displayed EXACTLY as stored from the CSV.
                # DO NOT add any calculation, summation, or derivation here.
                "received_sellable": row.received_sellable,
                "received_expired": row.received_expired,
                "total_accepted": row.total_accepted,
            }
        )

    return {
        "box_id": box.name,
        "rtv_number": box.rtv_number,
        "scheduled_customer": box.scheduled_customer,
        "items": items,
    }


@frappe.whitelist()
def generate_box_qr(box_id: str) -> dict:
    """
    (Re)generate the QR code for an existing RTV Box.

    Args:
        box_id: The Box ID (e.g. "BOX-000001").

    Returns:
        {"box_id": "BOX-000001", "qr_url": "/files/..."}
    """
    frappe.only_for(["System Manager", "RTV Box Manager User"])

    if not box_id:
        frappe.throw(_("Box ID is required."))

    if not frappe.db.exists("RTV Box", box_id):
        frappe.throw(_("Box not found: {0}").format(box_id), frappe.DoesNotExistError)

    box = frappe.get_doc("RTV Box", box_id)
    frappe.has_permission("RTV Box", doc=box, ptype="write", throw=True)

    qr_url = _generate_and_attach_qr(box_id)
    box.db_set("qr_code", qr_url)
    frappe.db.commit()

    return {"box_id": box_id, "qr_url": qr_url}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _generate_and_attach_qr(box_id: str) -> str:
    """
    Generate a PNG QR code that encodes *box_id* and attach it to the RTV Box.
    Returns the URL of the saved file.

    The QR code contains ONLY the Box ID string — nothing else.
    """
    try:
        import qrcode
        from qrcode.image.pil import PilImage
    except ImportError:
        frappe.throw(
            _(
                "The 'qrcode' Python library is not installed. "
                "Run: pip install 'qrcode[pil]'"
            ),
            title=_("Missing Dependency"),
        )

    # Generate QR — data is ONLY the box_id
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=4,
    )
    qr.add_data(box_id)
    qr.make(fit=True)

    img = qr.make_image(fill_color="black", back_color="white")

    # Save to bytes
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    img_bytes = buf.read()

    # Save as Frappe File
    filename = f"qr_{box_id}.png"
    file_doc = frappe.get_doc(
        {
            "doctype": "File",
            "file_name": filename,
            "attached_to_doctype": "RTV Box",
            "attached_to_name": box_id,
            "attached_to_field": "qr_code",
            "is_private": 0,
            "content": img_bytes,
        }
    )
    file_doc.insert(ignore_permissions=True)

    return file_doc.file_url
