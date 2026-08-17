frappe.pages["create-rtv-box"].on_page_load = function (wrapper) {
    frappe.ui.make_app_page({
        parent: wrapper,
        title: "Create RTV Box",
        single_column: true,
    });

    new CreateRTVBoxPage(wrapper);
};

class CreateRTVBoxPage {
    constructor(wrapper) {
        this.wrapper = wrapper;
        this.page = wrapper.page;
        this.csvContent = null;
        this.csvFilename = "";
        this.previewData = null;
        this.boxCreated = false;

        this.render();
        this.bindEvents();
    }

    render() {
        $(this.wrapper).find(".layout-main-section").html(`
<div class="rtv-create-page">

    <!-- ═══ STEP 1 — UPLOAD & INPUTS ═══ -->
    <div class="rtv-card" id="step-upload">
        <div class="rtv-card-header">
            <span class="rtv-step-badge">1</span>
            Upload CSV &amp; Enter Details
        </div>
        <div class="rtv-card-body">

            <div class="rtv-form-group">
                <label class="rtv-label" for="rtv-csv-file">CSV File <span class="req">*</span></label>
                <div class="rtv-file-drop" id="rtv-file-drop">
                    <div class="rtv-file-drop-inner">
                        <div class="rtv-file-icon">📄</div>
                        <div class="rtv-file-text">Drop CSV here or <label for="rtv-csv-file" class="rtv-browse-link">browse</label></div>
                        <div class="rtv-file-selected" id="rtv-file-selected" style="display:none"></div>
                    </div>
                    <input type="file" id="rtv-csv-file" accept=".csv,text/csv" style="display:none">
                </div>
            </div>

            <div class="rtv-row">
                <div class="rtv-form-group rtv-col">
                    <label class="rtv-label" for="rtv-number">RTV Number <span class="req">*</span></label>
                    <input type="text" id="rtv-number" class="rtv-input"
                           placeholder="e.g. RTV-NTI-26-00041">
                </div>
                <div class="rtv-form-group rtv-col">
                    <label class="rtv-label" for="scheduled-customer">Scheduled Customer <span class="req">*</span></label>
                    <input type="text" id="scheduled-customer" class="rtv-input"
                           placeholder="e.g. ABC Customer">
                </div>
            </div>

            <div class="rtv-actions">
                <button class="rtv-btn rtv-btn-primary" id="btn-validate">
                    <span class="btn-icon">✓</span> Validate CSV
                </button>
            </div>

            <div id="validate-error" class="rtv-alert rtv-alert-error" style="display:none"></div>

        </div>
    </div>

    <!-- ═══ STEP 2 — PREVIEW ═══ -->
    <div class="rtv-card" id="step-preview" style="display:none">
        <div class="rtv-card-header">
            <span class="rtv-step-badge rtv-step-badge--ok">2</span>
            CSV Preview
            <span class="rtv-row-count" id="preview-row-count"></span>
        </div>
        <div class="rtv-card-body">
            <div id="preview-summary" class="rtv-preview-summary"></div>
            <div class="rtv-table-wrapper">
                <table class="rtv-table" id="preview-table">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Item</th>
                            <th>Item Name</th>
                            <th class="num">Received Sellable</th>
                            <th class="num">Received Expired</th>
                            <th class="num">Total Accepted</th>
                        </tr>
                    </thead>
                    <tbody id="preview-body"></tbody>
                </table>
            </div>

            <div class="rtv-actions" id="create-action" style="display:none">
                <button class="rtv-btn rtv-btn-success" id="btn-create">
                    <span class="btn-icon">📦</span> Create Box
                </button>
            </div>

            <div id="create-error" class="rtv-alert rtv-alert-error" style="display:none"></div>
        </div>
    </div>

    <!-- ═══ STEP 3 — RESULT ═══ -->
    <div class="rtv-card rtv-card--success" id="step-result" style="display:none">
        <div class="rtv-card-header rtv-card-header--success">
            <span class="rtv-step-badge rtv-step-badge--ok">✓</span>
            Box Created Successfully!
        </div>
        <div class="rtv-card-body">
            <div class="rtv-result-grid">
                <div class="rtv-result-item">
                    <div class="rtv-result-label">Box ID</div>
                    <div class="rtv-result-value" id="result-box-id"></div>
                </div>
                <div class="rtv-result-item">
                    <div class="rtv-result-label">RTV Number</div>
                    <div class="rtv-result-value" id="result-rtv-number"></div>
                </div>
                <div class="rtv-result-item">
                    <div class="rtv-result-label">Scheduled Customer</div>
                    <div class="rtv-result-value" id="result-customer"></div>
                </div>
            </div>

            <div class="rtv-qr-section">
                <div class="rtv-qr-label">QR Code</div>
                <div class="rtv-qr-wrapper">
                    <img id="result-qr-img" src="" alt="QR Code" class="rtv-qr-img">
                </div>
            </div>

            <div class="rtv-result-actions">
                <button class="rtv-btn rtv-btn-primary" id="btn-print-label">
                    🖨️ Print QR Label
                </button>
                <a id="btn-open-box" href="#" class="rtv-btn rtv-btn-secondary">
                    📋 Open Box Record
                </a>
                <button class="rtv-btn rtv-btn-ghost" id="btn-create-another">
                    ➕ Create Another Box
                </button>
            </div>
        </div>
    </div>

</div>
        `);
    }

    bindEvents() {
        const self = this;
        const fileInput = document.getElementById("rtv-csv-file");
        const fileDropZone = document.getElementById("rtv-file-drop");

        // File input change
        fileInput.addEventListener("change", (e) => {
            const file = e.target.files[0];
            if (file) self.handleFileSelected(file);
        });

        // Drag & drop
        fileDropZone.addEventListener("dragover", (e) => {
            e.preventDefault();
            fileDropZone.classList.add("rtv-file-drop--over");
        });
        fileDropZone.addEventListener("dragleave", () => {
            fileDropZone.classList.remove("rtv-file-drop--over");
        });
        fileDropZone.addEventListener("drop", (e) => {
            e.preventDefault();
            fileDropZone.classList.remove("rtv-file-drop--over");
            const file = e.dataTransfer.files[0];
            if (file) self.handleFileSelected(file);
        });

        // Validate button
        document.getElementById("btn-validate").addEventListener("click", () => {
            self.validateCSV();
        });

        // Create Box button
        document.getElementById("btn-create").addEventListener("click", () => {
            if (!self.boxCreated) self.createBox();
        });

        // Print label
        document.getElementById("btn-print-label").addEventListener("click", () => {
            self.printLabel();
        });

        // Create another
        document.getElementById("btn-create-another").addEventListener("click", () => {
            location.reload();
        });
    }

    handleFileSelected(file) {
        if (!file.name.toLowerCase().endsWith(".csv")) {
            this.showError("validate-error", "Please select a .csv file.");
            return;
        }
        this.csvFilename = file.name;
        const reader = new FileReader();
        reader.onload = (e) => {
            this.csvContent = e.target.result;
            const selected = document.getElementById("rtv-file-selected");
            selected.textContent = `✓ ${file.name} (${this.formatBytes(file.size)})`;
            selected.style.display = "block";
            document.querySelector(".rtv-file-text").style.display = "none";
            this.clearError("validate-error");
        };
        reader.readAsText(file);
    }

    validateCSV() {
        const rtvNumber = document.getElementById("rtv-number").value.trim();
        const customer = document.getElementById("scheduled-customer").value.trim();

        this.clearError("validate-error");

        if (!this.csvContent) {
            this.showError("validate-error", "Please select a CSV file.");
            return;
        }
        if (!rtvNumber) {
            this.showError("validate-error", "Please enter the RTV Number.");
            document.getElementById("rtv-number").focus();
            return;
        }
        if (!customer) {
            this.showError("validate-error", "Please enter the Scheduled Customer.");
            document.getElementById("scheduled-customer").focus();
            return;
        }

        const btn = document.getElementById("btn-validate");
        btn.disabled = true;
        btn.textContent = "Validating…";

        frappe.call({
            method: "rtv_box_manager.api.box.validate_csv",
            args: {
                csv_content: this.csvContent,
                rtv_number: rtvNumber,
                scheduled_customer: customer,
            },
            callback: (r) => {
                btn.disabled = false;
                btn.innerHTML = "<span class='btn-icon'>✓</span> Validate CSV";

                if (r.exc) {
                    this.showError("validate-error", r.exc);
                    return;
                }
                const data = r.message;
                this.previewData = data;
                this.renderPreview(data, rtvNumber, customer);
            },
            error: (r) => {
                btn.disabled = false;
                btn.innerHTML = "<span class='btn-icon'>✓</span> Validate CSV";
                this.showError(
                    "validate-error",
                    r._server_messages
                        ? JSON.parse(r._server_messages)[0]
                        : "Validation failed. Check the CSV and inputs."
                );
            },
        });
    }

    renderPreview(data, rtvNumber, customer) {
        // Show summary
        document.getElementById("preview-summary").innerHTML = `
            <div class="rtv-summary-chips">
                <span class="chip"><b>RTV:</b> ${frappe.utils.escape_html(rtvNumber)}</span>
                <span class="chip"><b>Customer:</b> ${frappe.utils.escape_html(customer)}</span>
                <span class="chip chip--ok"><b>${data.row_count}</b> items found</span>
            </div>
        `;

        // Row count badge
        document.getElementById("preview-row-count").textContent =
            `(${data.row_count} rows)`;

        // Table body — show raw values as received from API (no calculation)
        const tbody = document.getElementById("preview-body");
        tbody.innerHTML = "";
        data.preview.forEach((row, idx) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td class="num">${idx + 1}</td>
                <td><code>${this.esc(row.item)}</code></td>
                <td>${this.esc(row.item_name)}</td>
                <td class="num">${this.fmtQty(row.received_sellable)}</td>
                <td class="num">${this.fmtQty(row.received_expired)}</td>
                <td class="num">${this.fmtQty(row.total_accepted)}</td>
            `;
            tbody.appendChild(tr);
        });

        // Show preview card
        document.getElementById("step-preview").style.display = "";
        document.getElementById("create-action").style.display = "";
        this.clearError("create-error");
        this.boxCreated = false;

        // Smooth scroll
        document.getElementById("step-preview").scrollIntoView({ behavior: "smooth" });
    }

    createBox() {
        const rtvNumber = document.getElementById("rtv-number").value.trim();
        const customer = document.getElementById("scheduled-customer").value.trim();

        const btn = document.getElementById("btn-create");
        btn.disabled = true;
        btn.textContent = "Creating…";
        this.clearError("create-error");

        frappe.call({
            method: "rtv_box_manager.api.box.create_box_from_csv",
            args: {
                csv_content: this.csvContent,
                rtv_number: rtvNumber,
                scheduled_customer: customer,
                csv_filename: this.csvFilename,
            },
            callback: (r) => {
                btn.disabled = false;
                btn.innerHTML = "<span class='btn-icon'>📦</span> Create Box";

                if (r.exc) {
                    this.showError("create-error", r.exc);
                    return;
                }
                const data = r.message;
                this.boxCreated = true; // prevent double-click duplicates
                this.showResult(data);
            },
            error: (r) => {
                btn.disabled = false;
                btn.innerHTML = "<span class='btn-icon'>📦</span> Create Box";
                this.showError(
                    "create-error",
                    r._server_messages
                        ? JSON.parse(r._server_messages)[0]
                        : "Failed to create box."
                );
            },
        });
    }

    showResult(data) {
        document.getElementById("result-box-id").textContent = data.box_id;
        document.getElementById("result-rtv-number").textContent = data.rtv_number;
        document.getElementById("result-customer").textContent = data.scheduled_customer;

        if (data.qr_url) {
            document.getElementById("result-qr-img").src = data.qr_url;
        }

        document.getElementById("btn-open-box").href =
            `/app/rtv-box/${encodeURIComponent(data.box_id)}`;

        document.getElementById("step-result").style.display = "";
        document.getElementById("step-result").scrollIntoView({ behavior: "smooth" });

        // Disable create button to prevent duplicates
        document.getElementById("btn-create").disabled = true;
        document.getElementById("btn-create").textContent = "Box Created ✓";
    }

    printLabel() {
        const boxId = document.getElementById("result-box-id").textContent;
        if (!boxId) return;

        // Open Frappe print with our custom print format
        const url = `/printview?doctype=RTV Box&name=${encodeURIComponent(boxId)}&format=RTV Box Label&no_letterhead=1`;
        window.open(url, "_blank");
    }

    // ── Utilities ──────────────────────────────────────────────────────────

    showError(elementId, message) {
        const el = document.getElementById(elementId);
        // Frappe server errors come wrapped in JSON arrays sometimes
        let msg = message;
        try {
            const parsed = JSON.parse(message);
            if (Array.isArray(parsed)) msg = parsed[0];
        } catch (_) { /* keep as-is */ }
        el.innerHTML = `⚠️ ${msg}`;
        el.style.display = "";
        el.scrollIntoView({ behavior: "smooth" });
    }

    clearError(elementId) {
        const el = document.getElementById(elementId);
        el.style.display = "none";
        el.innerHTML = "";
    }

    esc(str) {
        return frappe.utils.escape_html(String(str ?? ""));
    }

    fmtQty(val) {
        if (val === null || val === undefined || val === "") return '<span class="no-val">—</span>';
        return String(val);
    }

    formatBytes(bytes) {
        if (bytes < 1024) return bytes + " B";
        if (bytes < 1048576) return (bytes / 1024).toFixed(1) + " KB";
        return (bytes / 1048576).toFixed(1) + " MB";
    }
}
