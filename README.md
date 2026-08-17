# RTV Box QR Manager

A standalone Frappe/ERPNext application for managing RTV (Return to Vendor) boxes with QR code generation and scanning.

## Features

- Upload CSV files with item return data
- Enter RTV Number and Scheduled Customer
- Create Box records with auto-generated unique Box IDs (BOX-000001, BOX-000002, ...)
- Auto-generate QR codes encoding only the Box ID
- Print clean QR labels for physical boxes
- Scan QR codes via mobile camera to retrieve box information
- Display exact CSV values — no calculations performed

## CSV Format

Required columns (prefix-matched):
- `Item`
- `Item Name`
- `Received Sellable`
- `Received Expired`
- `Total Accepted`

## Installation

```bash
# From your frappe-bench directory
bench get-app rtv_box_manager /path/to/rtv_box_manager
bench --site your-site.localhost install-app rtv_box_manager
bench --site your-site.localhost migrate
bench build --app rtv_box_manager
```

## Usage

1. Navigate to **RTV Box Manager** workspace
2. Click **Create RTV Box**
3. Upload CSV, enter RTV Number and Scheduled Customer
4. Click **Validate CSV** → review preview
5. Click **Create Box** → QR code generated
6. Click **Print QR Label** → print and attach to physical box
7. Later: open **Scan RTV Box QR**, scan QR or enter Box ID manually

## Dependencies

- Frappe Framework v15+
- `qrcode[pil]` Python library (auto-installed)

## License

MIT
