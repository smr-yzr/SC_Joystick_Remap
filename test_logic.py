"""Tests der reinen Logik (Linux): python3 test_logic.py"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sc_data as D, sc_layout as L, sc_core, hid_axes as H

SAMPLES = ["/home/ubuntu/t/layout_5_0_exported.xml", "/home/ubuntu/t/layout_4_10_1_exported.xml",
           "/home/ubuntu/t/layout_yzr411_exported.xml"]
DB = D.ActionDB()


class TestData(unittest.TestCase):
    def test_counts(self):
        c = DB.counts()
        print("\nAktionen gesamt:", len(DB.actions), "| Joystick-belegbar:", c, "| alle:", DB.counts(False),
              f"| Labels EN {DB.found_en}/{DB.total_labels}, DE {DB.found_de}/{DB.total_labels}")
        self.assertGreater(c["total"], 800)
        self.assertGreater(c[D.AXIS], 40)

    def test_classification(self):
        k = lambda m, a: DB.get(m, a).kind
        for m, a in [("spaceship_movement", "v_pitch"), ("spaceship_movement", "v_strafe_longitudinal"),
                     ("spaceship_movement", "v_strafe_forward"), ("spaceship_movement", "v_accel_range_abs"),
                     ("spaceship_movement", "v_ifcs_speed_limiter_rel"), ("turret_movement", "turret_yaw"),
                     ("vehicle_driver", "v_move"), ("spaceship_mining", "v_mining_throttle")]:
            self.assertEqual(k(m, a), D.AXIS, a)
        for m, a in [("spaceship_movement", "v_pitch_up"), ("spaceship_movement", "v_strafe_up"),
                     ("spaceship_movement", "v_strafe_left"), ("spaceship_movement", "v_accel_range_up"),
                     ("seat_general", "v_eject"), ("spaceship_movement", "v_space_brake"),
                     ("spaceship_mining", "v_increase_mining_throttle")]:
            self.assertEqual(k(m, a), D.BUTTON, a)

    def test_localisation(self):
        a = DB.get("seat_general", "v_eject")
        self.assertEqual(a.en, "Eject"); self.assertEqual(a.de, "Herausschleudern")
        self.assertEqual(DB.get("spaceship_movement", "v_pitch").map_en, "Flight - Movement")
        ini = os.path.join(tempfile.mkdtemp(), "x.ini")
        open(ini, "w", encoding="utf-8-sig").write("Foo_Bar,P=Hallo\nOTHER=1\n")
        self.assertEqual(D.load_ini(ini, {"foo_bar"}), {"foo_bar": "Hallo"})

    def test_input_labels(self):
        self.assertEqual(D.input_label("y"), "Y-Axis")
        self.assertEqual(D.input_label("rotz"), "Z-Axis Rotation")
        self.assertEqual(D.input_label("hat1_up"), "Up (Hat 1)")
        self.assertEqual(D.input_label("button13", "de"), "Knopf 13")
        self.assertEqual(D.kind_of_input("hat1_left"), D.HAT)


class TestGuid(unittest.TestCase):
    def test_guid(self):
        self.assertEqual(D.guid_to_vidpid("{80CB3344-0000-0000-0000-504944564944}"), ("3344", "80CB"))
        self.assertEqual(D.vidpid_to_guid("044F", "0404"), "{0404044F-0000-0000-0000-504944564944}")
        self.assertIsNone(D.guid_to_vidpid("{6F1D2B61-D5A0-11CF-BFC7-444553540000}"))

    def test_match(self):
        devs = sc_core.devices(sc_core.read(SAMPLES[0]))
        hw = [dict(name=n, vid=v, pid=p) for n, v, p, *_ in H.DEMO_DEVICES]
        m = D.match_devices(hw, devs)
        self.assertEqual(m[0][:1], (1,)); self.assertEqual(m[1][0], 2); self.assertEqual(m[4][0], 3)
        self.assertEqual(m[2][0], 4); self.assertEqual(m[3][0], 5)
        self.assertTrue(all(v[2] == "VID/PID" for v in m.values()))
        # Fallback per Name (andere PID)
        m2 = D.match_devices([dict(name="LEFT VPC Stick WarBRD", vid="3344", pid="9999")], devs)
        self.assertEqual(m2[0], (1, "LEFT VPC Stick WarBRD", "Name"))

    def test_hid_names(self):
        raw = [dict(page=1, usage=0x36, idx=5), dict(page=1, usage=0x31, idx=1), dict(page=1, usage=0x30, idx=0),
               dict(page=1, usage=0x37, idx=6), dict(page=1, usage=0x38, idx=7)]
        self.assertEqual([a["name"] for a in H.assign_axis_names(raw)], ["x", "y", "slider1", "slider2"])
        self.assertEqual(H.hat_direction(0, 0, 7), {"up"}); self.assertEqual(H.hat_direction(6, 0, 7), {"left"})
        self.assertEqual(H.hat_direction(1, 0, 7), {"up", "right"}); self.assertIsNone(H.hat_direction(8, 0, 7))


class TestLayout(unittest.TestCase):
    def test_roundtrip(self):
        for p in SAMPLES:
            text = sc_core.read(p)
            before = sc_core.bindings(text)
            lay = L.Layout(p)
            out = os.path.join(tempfile.mkdtemp(), L.edited_name(p))
            lay.set_js("spaceship_movement", "v_pitch", 4, "y")             # aendern/neu
            lay.set_js("spaceship_movement", "v_strafe_longitudinal", 2, "slider1")
            lay.set_js("zz_new_map", "zz_action", 3, "button5")             # neue Actionmap
            lay.set_js("seat_general", "v_eject", 1, "")                    # explizit entbinden
            lay.set_invert(4, "flight_move_pitch", True)
            lay.save(out)
            t2 = sc_core.read(out)
            after = sc_core.bindings(t2)
            lay2 = L.Layout(out)
            self.assertEqual(lay2.js_binding("spaceship_movement", "v_pitch"), (4, "y"))
            self.assertEqual(lay2.js_binding("spaceship_movement", "v_strafe_longitudinal"), (2, "slider1"))
            self.assertEqual(lay2.js_binding("zz_new_map", "zz_action"), (3, "button5"))
            self.assertEqual(lay2.js_binding("seat_general", "v_eject"), (1, ""))
            self.assertTrue(lay2.get_invert(4, "flight_move_pitch"))
            changed = {("spaceship_movement", "v_pitch"), ("spaceship_movement", "v_strafe_longitudinal"),
                       ("seat_general", "v_eject")}
            key = lambda b: (b["map"], b["action"], b["input"])
            exp = {key(b) for b in before if not ((b["map"], b["action"]) in changed and b["dev"].startswith("js"))}
            got = {key(b) for b in after}
            self.assertTrue(exp <= got, f"{p}: verlorene Bindings {exp - got}")
            # Tastatur/Maus unveraendert
            nonjs = lambda bs: sorted(key(b) for b in bs if not b["dev"].startswith("js"))
            self.assertEqual(nonjs(before), nonjs(after))
            self.assertEqual(sc_core.devices(text), sc_core.devices(t2))
            self.assertEqual("\r\n" in text, "\r\n" in t2)
            self.assertIn('profileName="' + L.profile_name_for(out) + '"', t2)
            # Datei-Header + Optionen erhalten, remap-Tool kann die Datei weiter verarbeiten
            sc_core.remap(t2, text)
            # Ueberschreiben -> Backup
            _p, bak = lay2.save(out)
            self.assertTrue(bak and os.path.exists(bak))

    def test_reset_and_conflict(self):
        lay = L.Layout(SAMPLES[0])
        b = lay.all_js_bindings()
        (m, a), (i, k) = next((x, y) for x, y in b.items() if y[1].startswith("button"))
        self.assertIn(a, lay.users_of(m, i, k))
        lay.reset_js(m, a)
        self.assertIsNone(lay.js_binding(m, a))


if __name__ == "__main__":
    unittest.main(verbosity=2)
