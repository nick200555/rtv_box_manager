import frappe
from frappe.model.document import Document
from frappe.utils import now_datetime


class RTVBox(Document):
    """
    Main DocType for RTV Box QR Manager.

    IMPORTANT:
    - Do NOT calculate received_sellable, received_expired, or total_accepted.
    - All item values are copied directly from CSV by the API layer.
    - No formulas, no derivations, no stock entries.
    """

    def before_insert(self):
        """Set metadata fields before saving."""
        if not self.created_on:
            self.created_on = now_datetime()
        if not self.created_by_user:
            self.created_by_user = frappe.session.user

    def validate(self):
        """Basic validation — do not compute any quantities."""
        if not self.rtv_number:
            frappe.throw("RTV Number is required.")
        if not self.scheduled_customer:
            frappe.throw("Scheduled Customer is required.")

    def after_insert(self):
        """After creating the document, sync box_id with the document name."""
        if not self.box_id:
            self.db_set("box_id", self.name)
