// RTV Box — DocType form customizations
frappe.ui.form.on("RTV Box", {
    refresh(frm) {
        // ── Print QR Label button ─────────────────────────────
        frm.add_custom_button(__("Print QR Label"), function () {
            const url =
                `/printview?doctype=RTV%20Box&name=${encodeURIComponent(frm.doc.name)}&format=RTV%20Box%20Label&no_letterhead=1`;
            window.open(url, "_blank");
        }, __("Actions"));

        // ── Regenerate QR button ──────────────────────────────
        if (frm.doc.status === "Created" || frm.doc.status === "Draft") {
            frm.add_custom_button(__("Regenerate QR"), function () {
                frappe.call({
                    method: "rtv_box_manager.api.box.generate_box_qr",
                    args: { box_id: frm.doc.name },
                    freeze: true,
                    freeze_message: __("Generating QR…"),
                    callback(r) {
                        if (!r.exc) {
                            frappe.show_alert({
                                message: __("QR code regenerated successfully."),
                                indicator: "green",
                            });
                            frm.reload_doc();
                        }
                    },
                });
            }, __("Actions"));
        }

        // ── Scan QR shortcut ──────────────────────────────────
        frm.add_custom_button(__("Scan QR"), function () {
            frappe.set_route("scan-rtv-box-qr");
        });

        // ── Show QR prominently ───────────────────────────────
        if (frm.doc.qr_code && frm.fields_dict.qr_code) {
            // Already displayed by Attach Image field — nothing extra needed
        }
    },

    before_save(frm) {
        // Ensure no calculated values are accidentally introduced
        // The items child table is read-only; values come from CSV import only.
    },
});

frappe.ui.form.on("RTV Box Item", {
    // Child table rows are read-only — no client-side events needed.
    // Explicitly NO formula calculations here.
});
