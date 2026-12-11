#!/usr/bin/env python
"""Run Django management commands for FacultyFlow."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "facultyflow.settings")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
