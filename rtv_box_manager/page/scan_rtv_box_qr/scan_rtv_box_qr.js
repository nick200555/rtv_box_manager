frappe.pages["scan-rtv-box-qr"].on_page_load = function (wrapper) {
    frappe.ui.make_app_page({
        parent: wrapper,
        title: "Scan RTV Box QR",
        single_column: true,
    });

    new ScanRTVBoxPage(wrapper);
};

// html5-qrcode library — loaded dynamically from CDN
const HTML5QR_CDN =
    "https://cdnjs.cloudflare.com/ajax/libs/html5-qrcode/2.3.8/html5-qrcode.min.js";

class ScanRTVBoxPage {
    constructor(wrapper) {
        this.wrapper = wrapper;
        this.page = wrapper.page;
        this.scanner = null;
        this.scannerRunning = false;
        this.lastScanned = null;

        this.render();
        this.bindEvents();
        this.loadScannerLibrary();
    }

    render() {
        $(this.wrapper).find(".layout-main-section").html(`
<div class="rtv-scan-page">

    <!-- ═══ CAMERA SCANNER ═══ -->
    <div class="rtv-card">
        <div class="rtv-card-header">
            <span class="scan-icon">📷</span> Scan QR Code
        </div>
        <div class="rtv-card-body">
            <div id="scanner-status" class="rtv-alert rtv-alert-info">
                Loading camera library…
            </div>

            <div id="qr-reader" style="display:none; width:100%; max-width:500px; margin:0 auto;"></div>

            <div class="rtv-actions">
                <button class="rtv-btn rtv-btn-primary" id="btn-start-camera" disabled>
                    📷 Start Camera
                </button>
                <button class="rtv-btn rtv-btn-ghost" id="btn-stop-camera" style="display:none">
                    ⏹ Stop Camera
                </button>
            </div>
        </div>
    </div>

    <!-- ═══ MANUAL LOOKUP ═══ -->
    <div class="rtv-card">
        <div class="rtv-card-header">
            <span class="scan-icon">🔍</span> Manual Box ID Lookup
        </div>
        <div class="rtv-card-body">
            <p class="rtv-helper-text">
                If scanning is not available, enter the Box ID manually.
            </p>
            <div class="rtv-inline-form">
                <input type="text"
                       id="manual-box-id"
                       class="rtv-input rtv-input--large"
                       placeholder="BOX-000001"
                       autocomplete="off"
                       autocorrect="off"
                       spellcheck="false">
                <button class="rtv-btn rtv-btn-primary" id="btn-view-box">
                    View Box
                </button>
            </div>
            <div id="lookup-error" class="rtv-alert rtv-alert-error" style="display:none"></div>
        </div>
    </div>

    <!-- ═══ SCAN RESULT ═══ -->
    <div id="scan-result-section" style="display:none">

        <div class="rtv-card rtv-card--result">
            <div class="rtv-card-header rtv-card-header--info">
                <span class="scan-icon">📦</span> Box Details
                <button class="rtv-btn-icon rtv-close-result" id="btn-close-result" title="Close">✕</button>
            </div>
            <div class="rtv-card-body">
                <div class="rtv-result-grid rtv-result-grid--scan">
                    <div class="rtv-result-item">
                        <div class="rtv-result-label">Box ID</div>
                        <div class="rtv-result-value rtv-box-id-display" id="sr-box-id"></div>
                    </div>
                    <div class="rtv-result-item">
                        <div class="rtv-result-label">RTV Number</div>
                        <div class="rtv-result-value rtv-highlight" id="sr-rtv-number"></div>
                    </div>
                    <div class="rtv-result-item">
                        <div class="rtv-result-label">Scheduled Customer</div>
                        <div class="rtv-result-value rtv-highlight" id="sr-customer"></div>
                    </div>
                </div>
            </div>
        </div>

        <div class="rtv-card">
            <div class="rtv-card-header">
                <span class="scan-icon">📋</span> Contents
                <span class="rtv-row-count" id="sr-item-count"></span>
            </div>
            <div class="rtv-card-body">
                <div class="rtv-table-wrapper rtv-table-wrapper--scroll">
                    <table class="rtv-table rtv-table--mobile" id="sr-items-table">
                        <thead>
                            <tr>
                                <th>#</th>
                                <th>Item</th>
                                <th>Item Name</th>
                                <th class="num">Received<br>Sellable</th>
                                <th class="num">Received<br>Expired</th>
                                <th class="num">Total<br>Accepted</th>
                            </tr>
                        </thead>
                        <tbody id="sr-items-body"></tbody>
                    </table>
                </div>

                <div class="rtv-scan-actions">
                    <a id="sr-open-record" href="#" class="rtv-btn rtv-btn-secondary">
                        📋 Open Full Record
                    </a>
                    <button class="rtv-btn rtv-btn-ghost" id="btn-scan-again">
                        📷 Scan Another
                    </button>
                </div>
            </div>
        </div>

    </div>
</div>
        `);
    }

    bindEvents() {
        const self = this;

        document.getElementById("btn-start-camera").addEventListener("click", () => {
            self.startCamera();
        });
        document.getElementById("btn-stop-camera").addEventListener("click", () => {
            self.stopCamera();
        });
        document.getElementById("btn-view-box").addEventListener("click", () => {
            const boxId = document.getElementById("manual-box-id").value.trim();
            if (boxId) self.lookupBox(boxId);
        });
        document.getElementById("manual-box-id").addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                const boxId = e.target.value.trim();
                if (boxId) self.lookupBox(boxId);
            }
        });
        document.getElementById("btn-close-result").addEventListener("click", () => {
            document.getElementById("scan-result-section").style.display = "none";
            self.lastScanned = null;
        });
        document.getElementById("btn-scan-again").addEventListener("click", () => {
            document.getElementById("scan-result-section").style.display = "none";
            self.lastScanned = null;
            self.startCamera();
        });
    }

    loadScannerLibrary() {
        if (window.Html5Qrcode) {
            this.onLibraryReady();
            return;
        }
        const script = document.createElement("script");
        script.src = HTML5QR_CDN;
        script.onload = () => this.onLibraryReady();
        script.onerror = () => {
            document.getElementById("scanner-status").innerHTML =
                "⚠️ Could not load camera library. Use manual lookup below.";
        };
        document.head.appendChild(script);
    }

    onLibraryReady() {
        document.getElementById("scanner-status").innerHTML =
            "✓ Camera ready. Press <b>Start Camera</b> to scan a QR code.";
        document.getElementById("scanner-status").className = "rtv-alert rtv-alert-success";
        document.getElementById("btn-start-camera").disabled = false;
    }

    startCamera() {
        if (!window.Html5Qrcode) {
            frappe.msgprint("Camera library not loaded yet. Please try again.");
            return;
        }
        if (this.scannerRunning) return;

        const self = this;
        const qrContainer = document.getElementById("qr-reader");
        qrContainer.style.display = "";
        document.getElementById("btn-start-camera").style.display = "none";
        document.getElementById("btn-stop-camera").style.display = "";

        document.getElementById("scanner-status").innerHTML =
            "📷 Scanning… Point camera at a QR code.";
        document.getElementById("scanner-status").className = "rtv-alert rtv-alert-info";

        this.scanner = new Html5Qrcode("qr-reader");
        this.scannerRunning = true;

        Html5Qrcode.getCameras()
            .then((cameras) => {
                if (!cameras || cameras.length === 0) {
                    throw new Error("No camera found on this device.");
                }
                // Prefer back camera on mobile
                const backCam = cameras.find(
                    (c) =>
                        c.label.toLowerCase().includes("back") ||
                        c.label.toLowerCase().includes("rear") ||
                        c.label.toLowerCase().includes("environment")
                );
                const camId = backCam ? backCam.id : cameras[0].id;

                return self.scanner.start(
                    camId,
                    { fps: 10, qrbox: { width: 250, height: 250 } },
                    (decodedText) => {
                        // QR decoded — stop camera and look up box
                        self.stopCamera();
                        self.lookupBox(decodedText.trim());
                    },
                    null // ignore per-frame errors
                );
            })
            .catch((err) => {
                self.scannerRunning = false;
                qrContainer.style.display = "none";
                document.getElementById("btn-start-camera").style.display = "";
                document.getElementById("btn-stop-camera").style.display = "none";
                document.getElementById("scanner-status").innerHTML =
                    `⚠️ Camera error: ${err.message || err}. Use manual lookup.`;
                document.getElementById("scanner-status").className = "rtv-alert rtv-alert-error";
            });
    }

    stopCamera() {
        if (this.scanner && this.scannerRunning) {
            this.scanner.stop().then(() => {
                this.scannerRunning = false;
                document.getElementById("qr-reader").style.display = "none";
                document.getElementById("btn-start-camera").style.display = "";
                document.getElementById("btn-stop-camera").style.display = "none";
                document.getElementById("scanner-status").innerHTML =
                    "Camera stopped. Press <b>Start Camera</b> to scan again.";
                document.getElementById("scanner-status").className = "rtv-alert rtv-alert-info";
            }).catch(() => {
                this.scannerRunning = false;
            });
        }
    }

    lookupBox(boxId) {
        if (!boxId) return;
        if (this.lastScanned === boxId) return; // prevent duplicate lookup

        this.clearError("lookup-error");

        // Show loading state
        const resultSection = document.getElementById("scan-result-section");
        resultSection.style.display = "none";

        frappe.call({
            method: "rtv_box_manager.api.box.get_scan_result",
            args: { box_id: boxId },
            callback: (r) => {
                if (r.exc) {
                    this.showError(
                        "lookup-error",
                        `Box "${boxId}" not found or you do not have permission to view it.`
                    );
                    return;
                }
                const data = r.message;
                this.lastScanned = boxId;
                this.renderScanResult(data);
            },
            error: () => {
                this.showError(
                    "lookup-error",
                    `Box "${boxId}" not found.`
                );
            },
        });
    }

    renderScanResult(data) {
        // Box details — displayed verbatim, no calculations
        document.getElementById("sr-box-id").textContent = data.box_id || "";
        document.getElementById("sr-rtv-number").textContent = data.rtv_number || "";
        document.getElementById("sr-customer").textContent = data.scheduled_customer || "";

        document.getElementById("sr-item-count").textContent =
            `(${data.items.length} items)`;

        // Build items table
        // Values shown EXACTLY as stored from CSV — no calculations
        const tbody = document.getElementById("sr-items-body");
        tbody.innerHTML = "";
        data.items.forEach((row, idx) => {
            const tr = document.createElement("tr");
            tr.innerHTML = `
                <td class="num">${idx + 1}</td>
                <td><code>${this.esc(row.item)}</code></td>
                <td class="item-name-cell">${this.esc(row.item_name)}</td>
                <td class="num qty-cell">${this.fmtQty(row.received_sellable)}</td>
                <td class="num qty-cell">${this.fmtQty(row.received_expired)}</td>
                <td class="num qty-cell">${this.fmtQty(row.total_accepted)}</td>
            `;
            tbody.appendChild(tr);
        });

        document.getElementById("sr-open-record").href =
            `/app/rtv-box/${encodeURIComponent(data.box_id)}`;

        document.getElementById("scan-result-section").style.display = "";
        document.getElementById("scan-result-section").scrollIntoView({
            behavior: "smooth",
        });

        // Clear manual input
        document.getElementById("manual-box-id").value = "";
    }

    showError(elementId, message) {
        const el = document.getElementById(elementId);
        el.innerHTML = `⚠️ ${frappe.utils.escape_html(message)}`;
        el.style.display = "";
    }

    clearError(elementId) {
        const el = document.getElementById(elementId);
        el.innerHTML = "";
        el.style.display = "none";
    }

    esc(str) {
        return frappe.utils.escape_html(String(str ?? ""));
    }

    fmtQty(val) {
        if (val === null || val === undefined || val === "") {
            return '<span class="no-val">—</span>';
        }
        // Display exactly as stored — no formatting, no rounding
        return String(val);
    }
}
