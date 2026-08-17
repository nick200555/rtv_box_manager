"""
RTV Box Manager — CSV Import API
================================
Whitelisted endpoints for CSV validation and box creation from CSV data.
"""

import frappe
from rtv_box_manager.api.box import (
    validate_csv as _validate_csv,
    create_box_from_csv as _create_box_from_csv,
)


@frappe.whitelist()
def validate_csv(csv_content: str, rtv_number: str, scheduled_customer: str) -> dict:
    """Whitelisted endpoint to validate CSV and return preview."""
    return _validate_csv(
        csv_content=csv_content,
        rtv_number=rtv_number,
        scheduled_customer=scheduled_customer,
    )


@frappe.whitelist()
def create_box_from_csv(
    csv_content: str,
    rtv_number: str,
    scheduled_customer: str,
    csv_filename: str = "",
) -> dict:
    """Whitelisted endpoint to create box from validated CSV."""
    return _create_box_from_csv(
        csv_content=csv_content,
        rtv_number=rtv_number,
        scheduled_customer=scheduled_customer,
        csv_filename=csv_filename,
    )
