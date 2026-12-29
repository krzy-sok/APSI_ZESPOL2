#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys

import django


def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "APSI_Z2.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    try:
        execute_from_command_line(sys.argv)
    except django.db.utils.OperationalError as ex:
        print(f"Error dropping database: {ex}")
        print("Ensure to delete the database manually")
        print("Test database should be dropped before another test run.")

if __name__ == "__main__":
    main()
