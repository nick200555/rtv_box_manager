app_name = "rtv_box_manager"
app_title = "RTV Box Manager"
app_publisher = "DeHaat"
app_description = "RTV Box QR Manager — CSV-based RTV box creation, QR generation and scanning"
app_email = "admin@dehaat.com"
app_license = "mit"

# ---------------------------------------------------------------
# Apps screen entry
# ---------------------------------------------------------------
add_to_apps_screen = [
    {
        "name": "rtv_box_manager",
        "title": "RTV Box Manager",
        "route": "/app/rtv-box-manager",
    }
]

# ---------------------------------------------------------------
# Desk includes — loaded on every desk page
# ---------------------------------------------------------------
app_include_css = "/assets/rtv_box_manager/css/rtv_box_manager.css"
app_include_js = "/assets/rtv_box_manager/js/rtv_box_manager.js"

# ---------------------------------------------------------------
# Fixtures — exported and imported with the app
# ---------------------------------------------------------------
fixtures = [
    {
        "dt": "Workspace",
        "filters": [["name", "=", "RTV Box Manager"]]
    },
    {
        "dt": "Print Format",
        "filters": [["name", "=", "RTV Box Label"]]
    },
    {
        "dt": "Role",
        "filters": [["name", "in", ["RTV Box Manager User"]]]
    },
    {
        "dt": "Custom Field",
        "filters": [["dt", "=", "RTV Box"]]
    },
]

# ---------------------------------------------------------------
# DocType form JS customizations
# ---------------------------------------------------------------
doctype_js = {
    "RTV Box": "public/js/rtv_box.js",
}

# ---------------------------------------------------------------
# After migrate — create default role if it doesn't exist
# ---------------------------------------------------------------
after_migrate = "rtv_box_manager.setup.after_migrate"

# ---------------------------------------------------------------
# Required apps — standalone, only frappe core
# ---------------------------------------------------------------
required_apps = []
