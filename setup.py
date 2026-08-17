from setuptools import setup, find_packages

setup(
    name="rtv_box_manager",
    version="0.0.1",
    description="RTV Box QR Manager for Frappe/ERPNext",
    author="DeHaat",
    author_email="admin@dehaat.com",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=["frappe"],
)
