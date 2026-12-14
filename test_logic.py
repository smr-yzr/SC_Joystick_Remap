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


def _xml(devs, binds):
    """Minimales ActionMaps-XML fuer die Nummerierungs-Tests.
    devs: [(instance, product)], binds: [(map, action, input)]."""
    o = "\n".join(f' <options type="joystick" instance="{i}" Product="{p}">\n </options>' for i, p in devs)
    h = "\n".join(f' <joystick instance="{i}"/>' for i, _p in devs)
    am = {}
    for m, a, inp in binds:
        am.setdefault(m, []).append(f'  <action name="{a}">\n   <rebind input="{inp}"/>\n  </action>')
    maps = "\n".join(f' <actionmap name="{m}">\n' + "\n".join(v) + "\n </actionmap>" for m, v in am.items())
    return f'<?xml version="1.0" encoding="utf-8"?>\n<ActionMaps profileName="t">\n{o}\n{h}\n{maps}\n</ActionMaps>\n'


class TestNumbering(unittest.TestCase):
    DEVS = [(1, "A  {80CB3344-0000-0000-0000-504944564944}"),
            (2, "B  {0404044F-0000-0000-0000-504944564944}")]
    BINDS = [("m", "a1", "js1_x"), ("m", "a2", "js2_y"), ("m", "a3", "js2_button5")]

    def test_swap(self):
        lay = L.Layout(text=_xml(self.DEVS, self.BINDS))
        self.assertTrue(lay.renumber({1: 2, 2: 1}))
        self.assertEqual(lay.js_binding("m", "a1"), (2, "x"))
        self.assertEqual(lay.js_binding("m", "a2"), (1, "y"))
        self.assertEqual(lay.js_binding("m", "a3"), (1, "button5"))
        txt = lay.to_text()
        self.assertEqual(sorted(d[0] for d in sc_core.devices(txt)), [1, 2])
        self.assertIn('<joystick instance="1"/>', txt)
        self.assertIn('<joystick instance="2"/>', txt)
        L.Layout(text=txt)                       # muss wieder parsebar sein

    def test_identity(self):
        lay = L.Layout(text=_xml(self.DEVS, self.BINDS))
        self.assertFalse(lay.renumber({1: 1, 2: 2}))
        self.assertFalse(lay.dirty)
        self.assertEqual([d[0] for d in lay.devices], [1, 2])
        self.assertEqual(lay.js_binding("m", "a1"), (1, "x"))

    def test_products(self):
        lay = L.Layout(text=_xml(self.DEVS, self.BINDS))
        lay.renumber({1: 2, 2: 1}, {1: "NEU-A", 2: "NEU-B"})
        prods = {d[0]: d[1] for d in lay.devices}
        self.assertEqual(prods[1], "NEU-A")
        self.assertEqual(prods[2], "NEU-B")

    def test_remap_after_renumber(self):
        src = _xml(self.DEVS, self.BINDS)
        lay = L.Layout(text=src)
        lay.renumber({1: 2, 2: 1})
        out = lay.to_text()
        sc_core.remap(out, src)                  # Remap-Tool muss die Datei weiter verarbeiten
        self.assertEqual(len(sc_core.bindings(out)), len(self.BINDS))

    def test_partial_mapping(self):
        lay = L.Layout(text=_xml(self.DEVS, self.BINDS))
        self.assertTrue(lay.renumber({2: 5}))    # nur Geraet 2 umnummerieren
        self.assertEqual(lay.js_binding("m", "a1"), (1, "x"))
        self.assertEqual(lay.js_binding("m", "a2"), (5, "y"))
        self.assertEqual([d[0] for d in lay.devices], [1, 5])

    def test_log_numbering(self):
        """Game.log: 'Connected joystick<N>' -> jsN = N+1, letzter Block gewinnt."""
        root = tempfile.mkdtemp()
        mapd = os.path.join(root, "user", "client", "0", "controls", "mappings")
        os.makedirs(mapd)
        log = os.path.join(root, "Game.log")
        g = "{80CB3344-0000-0000-0000-504944564944}"
        with open(log, "w", encoding="utf-8") as f:
            f.write("alt\n- Connected joystick0: ALT  {0404044F-0000-0000-0000-504944564944}\n")
            f.write("- Connected joystick0: Throttle  {0404044F-0000-0000-0000-504944564944}\n")
            f.write(f"- Connected joystick1: LEFT VPC Stick WarBRD  {g}\n")
        got = D.log_numbering(mapd)
        self.assertIsNotNone(got)
        self.assertEqual([(d[0], d[2]) for d in got[2]],
                         [(1, "Throttle"), (2, "LEFT VPC Stick WarBRD")])
        self.assertEqual(got[2][1][3], g.strip("{}"))
        self.assertIsNone(D.log_numbering(tempfile.mkdtemp()))


class TestBranches(unittest.TestCase):
    """Game.log-Erkennung + jsN = N+1 fuer die Zweige LIVE und HOTFIX
    (...\\StarCitizen\\<ZWEIG>\\user\\client\\0\\controls\\mappings -> ...\\<ZWEIG>\\Game.log)."""
    GA = "{0404044F-0000-0000-0000-504944564944}"
    GB = "{80CB3344-0000-0000-0000-504944564944}"

    def _branch(self, branch):
        root = os.path.join(tempfile.mkdtemp(), "StarCitizen", branch)
        mapd = os.path.join(root, "user", "client", "0", "controls", "mappings")
        os.makedirs(mapd)
        log = os.path.join(root, "Game.log")
        with open(log, "w", encoding="utf-8") as f:
            f.write(f"<Init> - Connected joystick0: Throttle {self.GA}\n")
            f.write(f"<Init> - Connected joystick1: RIGHT VPC Panel #2 {self.GB}\n")
        return mapd, log

    def test_live_hotfix(self):
        for br in ("LIVE", "HOTFIX"):
            with self.subTest(branch=br):
                mapd, log = self._branch(br)
                self.assertEqual(os.path.normpath(D.game_log(mapd)), os.path.normpath(log))
                got = D.log_numbering(mapd)
                self.assertEqual(os.path.normpath(got[0]), os.path.normpath(log))
                self.assertEqual([(d[0], d[2], d[3]) for d in got[2]],
                                 [(1, "Throttle", self.GA.strip("{}")),
                                  (2, "RIGHT VPC Panel #2", self.GB.strip("{}"))])
                # sync_numbering waehlt Game.log als Quelle und nummeriert js1<->js2 um
                devs = [(1, f"RIGHT VPC Panel #2  {self.GB}"), (2, f"Throttle  {self.GA}")]
                lay = L.Layout(text=_xml(devs, [("m", "a1", "js1_x"), ("m", "a2", "js2_y")]))
                info = L.sync_numbering(lay, mapd)
                self.assertEqual(info["source"], "log")
                self.assertEqual(info["mapping"], {1: 2, 2: 1})
                self.assertEqual(lay.js_binding("m", "a1"), (2, "x"))
                self.assertEqual(lay.js_binding("m", "a2"), (1, "y"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
