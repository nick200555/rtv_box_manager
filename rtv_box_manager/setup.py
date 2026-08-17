"""
RTV Box Manager — post-migrate setup.
Creates the "RTV Box Manager User" role if it doesn't already exist.
"""
import frappe


def after_migrate():
    """Called by Frappe after every bench migrate."""
    _ensure_role("RTV Box Manager User")


def _ensure_role(role_name: str):
    if not frappe.db.exists("Role", role_name):
        role = frappe.new_doc("Role")
        role.role_name = role_name
        role.desk_access = 1
        role.insert(ignore_permissions=True)
        frappe.db.commit()
        frappe.logger().info(f"[RTV Box Manager] Created role: {role_name}")
