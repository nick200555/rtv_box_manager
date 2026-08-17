"""
RTV Box Manager — Scanner API
=============================
Whitelisted endpoint for QR scanning and Box ID retrieval.
"""

import frappe
from rtv_box_manager.api.box import get_scan_result as _get_scan_result


@frappe.whitelist(allow_guest=False)
def get_scan_result(box_id: str) -> dict:
    """
    Whitelisted endpoint called when a QR code is scanned or Box ID is entered.
    Returns stored values verbatim without any calculations.
    """
    return _get_scan_result(box_id=box_id)
