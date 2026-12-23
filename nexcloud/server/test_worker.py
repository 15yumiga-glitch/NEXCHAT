import json
import unittest
from unittest.mock import patch
import worker

class WorkerTests(unittest.TestCase):
    def test_health_check(self):
        result = worker.run_job({"kind":"health_check","payload":{}})
        self.assertTrue(result["ok"])
        self.assertIn("checked_at", result)

    def test_unknown_job_rejected(self):
        with self.assertRaises(ValueError):
            worker.run_job({"kind":"shell","payload":{"command":"echo unsafe"}})

    def test_training_step_limit(self):
        with self.assertRaises(ValueError):
            worker.run_job({"kind":"ai_training_cycle","payload":{"steps_per_cycle":100000}})

if __name__ == "__main__":
    unittest.main()
