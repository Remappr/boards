# SPDX-License-Identifier: Apache-2.0
"""Unit tests for tools/_lib.py, run by `tools/check selftest`."""

import unittest

import _lib
from _lib import ROOT, Catalog

DEV = ROOT / "devices" / "_test" / "x" / "device.json"


def dev(**kw):
    d = {"$schema": "../../../schema/device.schema.json", "schema": 1, "name": "t", "personality": "keyboard"}
    d.update(kw)
    return d


class Tools(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = Catalog()

    def lint(self, doc):
        return _lib.lint_device(DEV, doc, self.cat)[0]

    def test_pin_forms(self):
        nrf = self.cat.soc("nrf52840")
        st = self.cat.soc("stm32u575")
        nn = self.cat.controller("nice_nano_v2")
        xiao = self.cat.controller("xiao_ble")
        self.assertEqual(_lib.resolve_pin("D15", nn, nrf), ("P1.13", "&gpio1 13"))
        self.assertEqual(_lib.resolve_pin("p1.13", nn, nrf), ("P1.13", "&gpio1 13"))
        self.assertEqual(_lib.resolve_pin("D3", xiao, nrf), ("P0.29", "&xiao_d 3"))
        self.assertEqual(_lib.resolve_pin("PE11", None, st), ("PE11", "&gpioe 11"))
        self.assertIsNone(_lib.resolve_pin("PA16", None, st))
        self.assertIsNone(_lib.resolve_pin("D11", nn, nrf))

    def test_clean_device(self):
        rep = self.lint(dev(controller="nucleo_u5a5zj_q", matrix={"rows": ["PA0"], "cols": ["PB0"]}))
        self.assertEqual(rep.errors, [])

    def test_conflict_and_reserved(self):
        rep = self.lint(dev(controller="nucleo_u5a5zj_q", matrix={"rows": ["PA0", "PC13"], "cols": ["PA0"]}))
        self.assertTrue(any("used twice" in e for e in rep.errors))
        self.assertTrue(any("reserved" in e and "PC13" in e for e in rep.errors))

    def test_u575_budget(self):
        rep = self.lint(dev(controller="nucleo_u575zi_q"))
        self.assertEqual(rep.errors, [])
        self.assertTrue(any("hid_mouse dropped" in n for n in rep.info))
        rep = self.lint(dev(personality="dongle", controller="nucleo_u575zi_q",
                            communication={"wireless": {"role": "receiver", "protocols": ["esb"]}}))
        self.assertTrue(any("endpoint budget" in e for e in rep.errors))
        self.assertTrue(any("esb needs a radio" in e for e in rep.errors))

    def test_links(self):
        rep = self.lint(dev(controller="nrf52840dk", communication={"nodeBus": {"role": "main", "transport": "usart", "bus": "uart1"}}))
        self.assertTrue(any("falls back to a plain UART" in w for w in rep.warnings))
        rep = self.lint(dev(controller="nucleo_u5a5zj_q", communication={"wireless": {"protocols": ["esb"], "coproc": {
            "controller": "nrf54l15dk", "bus": "spi1", "cs": "PA4", "irq": "PA5"}}}))
        self.assertEqual(rep.errors, [])

    def test_canonical_strips_defaults(self):
        d = dev(controller="nice_nano_v2", flashmap="default", matrix={"rows": ["D4"], "cols": ["D5"], "diodeDirection": "col2row"},
                leds={"part": "ws2812b", "pin": "D6", "count": 1, "colorOrder": "GRB"}, parts=[])
        out, notes = _lib.canonicalize(DEV, d, self.cat)
        self.assertNotIn("diodeDirection", out["matrix"])
        self.assertNotIn("colorOrder", out["leds"])
        self.assertNotIn("flashmap", out)
        self.assertNotIn("parts", out)
        self.assertEqual(len(notes), 4)


if __name__ == "__main__":
    unittest.main()
