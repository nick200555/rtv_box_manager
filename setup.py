from setuptools import setup, find_packages

with open("requirements.txt") as f:
    install_requires = [
        line.strip()
        for line in f
        if line.strip() and not line.startswith("#")
    ]

from rtv_box_manager import __version__ as version

setup(
    name="rtv_box_manager",
    version=version,
    description="RTV Box QR Manager for Frappe/ERPNext",
    author="DeHaat",
    author_email="admin@dehaat.com",
    packages=find_packages(),
    zip_safe=False,
    include_package_data=True,
    install_requires=install_requires,
)
