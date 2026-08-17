import frappe
from frappe.model.document import Document


class RTVBoxItem(Document):
    """
    Child DocType for RTV Box.

    IMPORTANT: This class must NEVER calculate or derive any field values.
    All field values (received_sellable, received_expired, total_accepted)
    must be set directly from the CSV source. No formulas. No computations.
    """
    pass
