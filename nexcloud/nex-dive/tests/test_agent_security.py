import unittest
from security import is_allowed_local_request


class LocalRequestSecurityTests(unittest.TestCase):
    def test_accepts_loopback_ip_and_local_host(self):
        self.assertTrue(is_allowed_local_request("127.0.0.1", "127.0.0.1:8765"))

    def test_accepts_ipv6_loopback(self):
        self.assertTrue(is_allowed_local_request("::1", "localhost:8765"))

    def test_rejects_non_loopback_client(self):
        self.assertFalse(is_allowed_local_request("192.168.1.20", "127.0.0.1:8765"))

    def test_rejects_unexpected_host(self):
        self.assertFalse(is_allowed_local_request("127.0.0.1", "attacker.example"))

    def test_rejects_external_origin(self):
        self.assertFalse(is_allowed_local_request("127.0.0.1", "127.0.0.1:8765", "https://attacker.example"))

    def test_rejects_external_referer(self):
        self.assertFalse(is_allowed_local_request("127.0.0.1", "localhost:8765", referer="https://attacker.example/"))

    def test_accepts_local_origin_and_referer(self):
        self.assertTrue(is_allowed_local_request(
            "127.0.0.1", "localhost:8765",
            "http://localhost:8765", "http://localhost:8765/app",
        ))


if __name__ == "__main__":
    unittest.main()
