"""Deliberately damage each planned 2 × 2 route in memory and check that it is rejected."""

import unittest

import build_quad_tile_2x2 as quad
import build_target_tile2x2_v2 as target


class RouteTests(unittest.TestCase):
    def test_unconnected_shapes(self) -> None:
        for tile in (quad, target):
            r = tile.r
            order = tile.PIN_ORDER
            r.check_connections(order)
            vias, port = r.vias, r.ports["qn0"]
            try:
                # Same coordinates, wrong pair of metal layers.
                r.vias = [(net, "via1" if net == "qn0" else via, xy) for net, via, xy in vias]
                with self.assertRaisesRegex(ValueError, "qn0"):
                    r.check_connections(order)
                r.vias = vias
                r.ports["qn0"] = ("metal5", (-2.0, 1.0, -1.0, 2.0))
                with self.assertRaisesRegex(ValueError, "qn0"):
                    r.check_connections(order)
            finally:
                r.vias = vias
                r.ports["qn0"] = port

            r.nets["qn3"], r.nets["qn0"] = r.nets["qn0"], r.nets["qn3"]
            try:
                with self.assertRaisesRegex(ValueError, "qn[03]"):
                    r.check_connections(order)
            finally:
                r.nets["qn3"], r.nets["qn0"] = r.nets["qn0"], r.nets["qn3"]
            r.check_connections(order)


if __name__ == "__main__":
    unittest.main()
