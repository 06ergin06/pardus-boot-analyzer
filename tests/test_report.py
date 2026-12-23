"""Run with: python3 -m unittest discover tests"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from src.report import _Report, write_report
from src.system_manager import SystemManager

CHAIN = """The time when unit became active or started is printed after the "@" character.
The time the unit took to start is printed after the "+" character.

graphical.target @1min 13.418s
└─docker.service @1min 9.766s +3.651s
  └─network.target @8.271s
    └─-.mount @571ms +12ms
"""


def data(service_count):
    return {
        "info": {"os": "Pardus", "kernel": "6.12", "ram": "8 GB", "uptime": "1"},
        "total_time": "40.8s",
        "phases": [(2, "Kernel", "4.7s"), (4, "Userspace", "13.8s")] if service_count else [],
        "chain": SystemManager.parse_critical_chain(CHAIN) if service_count else [],
        "blame": [{"name": "a.service", "time": "1.2s"}] * service_count,
        "optimizable": [{"name": "a.service", "time_str": "1.2s", "suggestion": "word " * 60}] * service_count,
        "savings": 1.2 * service_count,
        "format_time": str,
    }


class ReportTest(unittest.TestCase):
    def test_chain_is_in_start_order_without_untimed_units(self):
        self.assertEqual(SystemManager.parse_critical_chain(CHAIN), [
            {"name": "-.mount", "start": "571ms", "time": "12ms"},
            {"name": "docker.service", "start": "1min 9.766s", "time": "3.651s"},
        ])

    def test_long_report_continues_on_more_pages(self):
        self.assertGreater(_Report(None, data(40), 0).draw(), 2)

    def test_report_without_boot_data_is_written(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "r.pdf")
            write_report(path, data(0))
            with open(path, "rb") as f:
                self.assertEqual(f.read(4), b"%PDF")


if __name__ == "__main__":
    unittest.main()
