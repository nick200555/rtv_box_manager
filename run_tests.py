"""
Convenience test runner for RTV Box Manager.
Usage:
    python run_tests.py
"""
import sys
import os
import unittest

# Ensure the app root is in PYTHONPATH
app_root = os.path.dirname(os.path.abspath(__file__))
if app_root not in sys.path:
    sys.path.insert(0, app_root)

if __name__ == "__main__":
    from rtv_box_manager.tests.test_rtv_box import *
    unittest.main()
