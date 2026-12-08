from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from asc2drawio.core import Symbol, convert, parse_asc, transform


class ConversionTests(unittest.TestCase):
    def test_sample(self):
        circuit = parse_asc(Path("example/RLC.asc"))
        self.assertEqual(len(circuit.wires), 9)
        self.assertEqual([s.attributes["InstName"] for s in circuit.symbols], ["R1", "L1", "C1", "V1"])
        self.assertEqual(circuit.flags, [(-64, 256, "0")])
        self.assertFalse(circuit.warnings)

    def test_rotated_sample_terminals(self):
        circuit = parse_asc(Path("example/RLC.asc"))
        expected = [[(112, 96), (32, 96)], [(160, 96), (240, 96)], [(320, 128), (320, 192)], [(-64, 128), (-64, 208)]]
        pins = [[(16, 16), (16, 96)], [(16, 16), (16, 96)], [(16, 0), (16, 64)], [(0, 16), (0, 96)]]
        for symbol, local, targets in zip(circuit.symbols, pins, expected):
            for pin, target in zip(local, targets):
                actual = transform(symbol, *pin)
                self.assertAlmostEqual(actual[0], target[0])
                self.assertAlmostEqual(actual[1], target[1])
        self.assertEqual(transform(Symbol("res", 0, 0, "M0"), 16, 96), (-16, 96))

    def test_portable_symbol_and_xml(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "custom.asy").write_text("LINE Normal 0 0 16 0\nWINDOW 0 0 16 Left 2\n")
            (path / "input.asc").write_text("Version 4\nSYMBOL custom -16 0 R90\nSYMATTR InstName A&1\n")
            circuit = parse_asc(path / "input.asc")
            root = ET.fromstring(convert(circuit, [path]))
            self.assertFalse(circuit.warnings)
            self.assertTrue(any(c.get("value") == "A&1" for c in root.iter("mxCell")))
            ids = {c.get("id") for c in root.iter("mxCell")}
            self.assertTrue(all(c.get("parent") in ids for c in root.iter("mxCell") if c.get("parent")))


if __name__ == "__main__":
    unittest.main()
