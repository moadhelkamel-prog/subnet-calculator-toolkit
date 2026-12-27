"""Tests unitaires pour subnet_toolkit (unittest, bibliothèque standard).

Lancer depuis la racine du projet :
    python3 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from subnet_toolkit import allocate_vlsm, contains, subnet_info


class TestInfo(unittest.TestCase):
    def test_info_192_168_1_10_slash_24(self):
        info = subnet_info("192.168.1.10/24")
        self.assertEqual(info["network"], "192.168.1.0")
        self.assertEqual(info["broadcast"], "192.168.1.255")
        self.assertEqual(info["netmask"], "255.255.255.0")
        self.assertEqual(info["wildcard"], "0.0.0.255")
        self.assertEqual(info["first_host"], "192.168.1.1")
        self.assertEqual(info["last_host"], "192.168.1.254")
        self.assertEqual(info["total_addresses"], 256)
        self.assertEqual(info["usable_hosts"], 254)
        self.assertTrue(info["is_private"])

    def test_info_10_0_0_0_slash_30(self):
        info = subnet_info("10.0.0.0/30")
        self.assertEqual(info["network"], "10.0.0.0")
        self.assertEqual(info["broadcast"], "10.0.0.3")
        self.assertEqual(info["netmask"], "255.255.255.252")
        self.assertEqual(info["wildcard"], "0.0.0.3")
        self.assertEqual(info["first_host"], "10.0.0.1")
        self.assertEqual(info["last_host"], "10.0.0.2")
        self.assertEqual(info["total_addresses"], 4)
        self.assertEqual(info["usable_hosts"], 2)
        self.assertTrue(info["is_private"])

    def test_info_public_address(self):
        info = subnet_info("8.8.8.8/24")
        self.assertEqual(info["network"], "8.8.8.0")
        self.assertFalse(info["is_private"])

    def test_info_slash_31_point_to_point(self):
        info = subnet_info("192.168.1.0/31")
        self.assertEqual(info["network"], "192.168.1.0")
        self.assertEqual(info["broadcast"], "192.168.1.1")
        self.assertEqual(info["netmask"], "255.255.255.254")
        self.assertEqual(info["first_host"], "192.168.1.0")
        self.assertEqual(info["last_host"], "192.168.1.1")
        self.assertEqual(info["usable_hosts"], 2)

    def test_info_slash_32_single_host(self):
        info = subnet_info("192.168.1.7/32")
        self.assertEqual(info["network"], "192.168.1.7")
        self.assertEqual(info["broadcast"], "192.168.1.7")
        self.assertEqual(info["netmask"], "255.255.255.255")
        self.assertEqual(info["wildcard"], "0.0.0.0")
        self.assertEqual(info["first_host"], "192.168.1.7")
        self.assertEqual(info["last_host"], "192.168.1.7")
        self.assertEqual(info["usable_hosts"], 1)

    def test_info_invalid_cidr(self):
        with self.assertRaises(ValueError):
            subnet_info("192.168.1.0/33")
        with self.assertRaises(ValueError):
            subnet_info("192.168.1.0")
        with self.assertRaises(ValueError):
            subnet_info("999.168.1.0/24")


class TestContains(unittest.TestCase):
    def test_contains_true(self):
        self.assertTrue(contains("192.168.1.0/24", "192.168.1.42"))
        self.assertTrue(contains("192.168.1.0/24", "192.168.1.0"))
        self.assertTrue(contains("192.168.1.0/24", "192.168.1.255"))
        self.assertTrue(contains("10.0.0.0/8", "10.20.30.40"))

    def test_contains_false(self):
        self.assertFalse(contains("192.168.1.0/24", "192.168.2.1"))
        self.assertFalse(contains("192.168.1.0/25", "192.168.1.200"))
        self.assertFalse(contains("10.0.0.0/8", "11.0.0.1"))

    def test_contains_accepts_host_address_as_base(self):
        # La base n'a pas besoin d'être l'adresse réseau.
        self.assertTrue(contains("192.168.1.10/24", "192.168.1.99"))


class TestVlsm(unittest.TestCase):
    def test_vlsm_50_20_10_2_in_slash_24(self):
        allocations = allocate_vlsm("192.168.1.0/24", [50, 20, 10, 2])
        self.assertEqual(
            [a["cidr"] for a in allocations],
            ["192.168.1.0/26", "192.168.1.64/27", "192.168.1.96/28", "192.168.1.112/30"],
        )
        self.assertEqual([a["usable_hosts"] for a in allocations], [62, 30, 14, 2])
        self.assertEqual([a["hosts_needed"] for a in allocations], [50, 20, 10, 2])

        first = allocations[0]
        self.assertEqual(first["first_host"], "192.168.1.1")
        self.assertEqual(first["last_host"], "192.168.1.62")
        self.assertEqual(first["broadcast"], "192.168.1.63")

        last = allocations[-1]
        self.assertEqual(last["first_host"], "192.168.1.113")
        self.assertEqual(last["last_host"], "192.168.1.114")
        self.assertEqual(last["broadcast"], "192.168.1.115")

    def test_vlsm_sorts_largest_first(self):
        # Même résultat quel que soit l'ordre des demandes en entrée.
        shuffled = allocate_vlsm("192.168.1.0/24", [2, 50, 10, 20])
        ordered = allocate_vlsm("192.168.1.0/24", [50, 20, 10, 2])
        self.assertEqual(
            [a["cidr"] for a in shuffled],
            [a["cidr"] for a in ordered],
        )

    def test_vlsm_overflow_raises(self):
        # 200 + 100 hôtes ne tiennent pas dans un /24 (256 adresses).
        with self.assertRaises(ValueError):
            allocate_vlsm("192.168.1.0/24", [200, 100])
        # Une seule demande plus grande que le réseau de base.
        with self.assertRaises(ValueError):
            allocate_vlsm("192.168.1.0/24", [300])

    def test_vlsm_invalid_hosts(self):
        with self.assertRaises(ValueError):
            allocate_vlsm("192.168.1.0/24", [0])
        with self.assertRaises(ValueError):
            allocate_vlsm("192.168.1.0/24", [])


if __name__ == "__main__":
    unittest.main()
