"""Gamecontroller unter Windows per hid.dll/setupapi (ctypes) auflisten, Achsen mit Star-Citizen-Namen
(x, y, z, rotx, roty, rotz, slider1, slider2) bestimmen und Live-Werte in Hintergrund-Threads lesen.
Fehler betreffen immer nur das jeweilige Geraet. SCJM_DEMO=1 liefert Demo-Geraete (fuer Screenshots/Wine)."""
import os, re, sys, time, math, threading

AXIS_ORDER = ("x", "y", "z", "rotx", "roty", "rotz", "slider1", "slider2")
GD_AXIS = {0x30: "x", 0x31: "y", 0x32: "z", 0x33: "rotx", 0x34: "roty", 0x35: "rotz"}
GD_SLIDER = (0x36, 0x37, 0x38)                  # Slider, Dial, Wheel -> slider1/2
SIM_RUDDER, SIM_SLIDERS = 0xBA, (0xBB, 0xC4, 0xC5, 0xC8)   # Simulation-Page (Throttle, Gas, Bremse, Lenkung)
HAT_USAGE = 0x39


class Device:
    def __init__(self, name, vid, pid, path=""):
        self.name, self.vid, self.pid, self.path = name, vid.upper(), pid.upper(), path
        self.axes = []          # dicts: name, usage, page, lc, min, max, bits
        self.buttons = 0
        self.hats = []          # dicts: lc, min, max, usage
        self.report_len = 0
        self.report_ids = []
        self.btn_lcs = [0]
        self.live = False       # Live-Werte verfuegbar
        self.error = ""         # Hinweis als str oder (i18n-key, kwargs), falls etwas nicht geht
        self.values = {}        # axis name -> 0..1
        self.pressed = set()    # Knopf-Nummern
        self.hat_dirs = {}      # hat nr -> 'up'/'down'/'left'/'right'/... oder None
        self.updated = 0.0
        self._pp = None

    @property
    def axis_names(self):
        return [a["name"] for a in self.axes]

    def snapshot(self):
        return dict(self.values), set(self.pressed), dict(self.hat_dirs)


def hat_direction(value, lo, hi):
    """HID-Hat-Wert -> Richtungsmenge (z.B. {'up','right'}), None = Mitte."""
    n = hi - lo + 1
    if n <= 0 or value < lo or value > hi:
        return None
    deg = (value - lo) * 360.0 / n
    dirs = set()
    if deg >= 292.5 or deg <= 67.5: dirs.add("up")
    if 22.5 <= deg <= 157.5: dirs.add("right")
    if 112.5 <= deg <= 247.5: dirs.add("down")
    if 202.5 <= deg <= 337.5: dirs.add("left")
    return dirs or None


def assign_axis_names(raw):
    """raw: Liste dicts mit page, usage, idx (DataIndex). Setzt 'name' nach DirectInput/SC-Logik."""
    taken, out = set(), []
    for a in raw:
        if a["page"] == 1 and a["usage"] in GD_AXIS:
            a["name"] = GD_AXIS[a["usage"]]; taken.add(a["name"]); out.append(a)
    rest = sorted([a for a in raw if a not in out], key=lambda a: a["idx"])
    sl = 0
    for a in rest:
        if a["page"] == 2 and a["usage"] == SIM_RUDDER and "rotz" not in taken:
            a["name"] = "rotz"; taken.add("rotz"); out.append(a); continue
        if (a["page"] == 1 and a["usage"] in GD_SLIDER) or (a["page"] == 2 and a["usage"] in SIM_SLIDERS + (SIM_RUDDER,)):
            if sl < 2:
                sl += 1; a["name"] = f"slider{sl}"; out.append(a)
    out.sort(key=lambda a: AXIS_ORDER.index(a["name"]))
    return out


# ====================================================================== Windows-HID
if sys.platform == "win32":
    import ctypes, ctypes.wintypes as wt

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', wt.DWORD), ('Data2', wt.WORD), ('Data3', wt.WORD), ('Data4', ctypes.c_ubyte * 8)]

    class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
        _fields_ = [('cbSize', wt.DWORD), ('InterfaceClassGuid', GUID), ('Flags', wt.DWORD), ('Reserved', ctypes.c_void_p)]

    class HIDD_ATTRIBUTES(ctypes.Structure):
        _fields_ = [('Size', wt.ULONG), ('VendorID', wt.USHORT), ('ProductID', wt.USHORT), ('VersionNumber', wt.USHORT)]

    class HIDP_CAPS(ctypes.Structure):
        _fields_ = [('Usage', wt.USHORT), ('UsagePage', wt.USHORT), ('InputReportByteLength', wt.USHORT),
                    ('OutputReportByteLength', wt.USHORT), ('FeatureReportByteLength', wt.USHORT),
                    ('Reserved', wt.USHORT * 17), ('NumberLinkCollectionNodes', wt.USHORT),
                    ('NumberInputButtonCaps', wt.USHORT), ('NumberInputValueCaps', wt.USHORT),
                    ('NumberInputDataIndices', wt.USHORT), ('NumberOutputButtonCaps', wt.USHORT),
                    ('NumberOutputValueCaps', wt.USHORT), ('NumberOutputDataIndices', wt.USHORT),
                    ('NumberFeatureButtonCaps', wt.USHORT), ('NumberFeatureValueCaps', wt.USHORT),
                    ('NumberFeatureDataIndices', wt.USHORT)]

    class HIDP_VALUE_CAPS(ctypes.Structure):
        _fields_ = [('UsagePage', wt.USHORT), ('ReportID', ctypes.c_ubyte), ('IsAlias', ctypes.c_ubyte),
                    ('BitField', wt.USHORT), ('LinkCollection', wt.USHORT), ('LinkUsage', wt.USHORT),
                    ('LinkUsagePage', wt.USHORT), ('IsRange', ctypes.c_ubyte), ('IsStringRange', ctypes.c_ubyte),
                    ('IsDesignatorRange', ctypes.c_ubyte), ('IsAbsolute', ctypes.c_ubyte), ('HasNull', ctypes.c_ubyte),
                    ('Reserved', ctypes.c_ubyte), ('BitSize', wt.USHORT), ('ReportCount', wt.USHORT),
                    ('Reserved2', wt.USHORT * 5), ('UnitsExp', wt.ULONG), ('Units', wt.ULONG),
                    ('LogicalMin', ctypes.c_long), ('LogicalMax', ctypes.c_long),
                    ('PhysicalMin', ctypes.c_long), ('PhysicalMax', ctypes.c_long),
                    ('UsageMin', wt.USHORT), ('UsageMax', wt.USHORT), ('StringMin', wt.USHORT), ('StringMax', wt.USHORT),
                    ('DesignatorMin', wt.USHORT), ('DesignatorMax', wt.USHORT), ('DataIndexMin', wt.USHORT), ('DataIndexMax', wt.USHORT)]

    class HIDP_BUTTON_CAPS(ctypes.Structure):
        _fields_ = [('UsagePage', wt.USHORT), ('ReportID', ctypes.c_ubyte), ('IsAlias', ctypes.c_ubyte),
                    ('BitField', wt.USHORT), ('LinkCollection', wt.USHORT), ('LinkUsage', wt.USHORT),
                    ('LinkUsagePage', wt.USHORT), ('IsRange', ctypes.c_ubyte), ('IsStringRange', ctypes.c_ubyte),
                    ('IsDesignatorRange', ctypes.c_ubyte), ('IsAbsolute', ctypes.c_ubyte),
                    ('ReportCount', wt.USHORT), ('Reserved2', wt.USHORT), ('Reserved', wt.ULONG * 9),
                    ('UsageMin', wt.USHORT), ('UsageMax', wt.USHORT), ('StringMin', wt.USHORT), ('StringMax', wt.USHORT),
                    ('DesignatorMin', wt.USHORT), ('DesignatorMax', wt.USHORT), ('DataIndexMin', wt.USHORT), ('DataIndexMax', wt.USHORT)]

    HIDP_STATUS_SUCCESS = 0x00110000
    GENERIC_READ = 0x80000000
    INVALID = ctypes.c_void_p(-1).value
    _libs = {}

    def _L():
        if not _libs:
            s = ctypes.WinDLL('setupapi', use_last_error=True)
            h = ctypes.WinDLL('hid', use_last_error=True)
            k = ctypes.WinDLL('kernel32', use_last_error=True)
            s.SetupDiGetClassDevsW.restype = ctypes.c_void_p
            s.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), wt.LPCWSTR, wt.HWND, wt.DWORD]
            s.SetupDiEnumDeviceInterfaces.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(GUID), wt.DWORD, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
            s.SetupDiGetDeviceInterfaceDetailW.argtypes = [ctypes.c_void_p, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
            s.SetupDiDestroyDeviceInfoList.argtypes = [ctypes.c_void_p]
            k.CreateFileW.restype = ctypes.c_void_p
            k.CreateFileW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
            k.ReadFile.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD), ctypes.c_void_p]
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            h.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
            h.HidD_GetPreparsedData.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
            h.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
            h.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
            h.HidP_GetValueCaps.argtypes = [ctypes.c_int, ctypes.POINTER(HIDP_VALUE_CAPS), ctypes.POINTER(wt.USHORT), ctypes.c_void_p]
            h.HidP_GetButtonCaps.argtypes = [ctypes.c_int, ctypes.POINTER(HIDP_BUTTON_CAPS), ctypes.POINTER(wt.USHORT), ctypes.c_void_p]
            h.HidP_GetUsageValue.argtypes = [ctypes.c_int, wt.USHORT, wt.USHORT, wt.USHORT, ctypes.POINTER(wt.ULONG), ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
            h.HidP_GetUsageValue.restype = ctypes.c_long
            h.HidP_GetUsages.argtypes = [ctypes.c_int, wt.USHORT, wt.USHORT, ctypes.POINTER(wt.USHORT), ctypes.POINTER(wt.ULONG), ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
            h.HidP_GetUsages.restype = ctypes.c_long
            h.HidD_GetProductString.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
            h.HidD_GetAttributes.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDD_ATTRIBUTES)]
            h.HidD_GetInputReport.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wt.ULONG]
            _libs.update(s=s, h=h, k=k)
        return _libs['s'], _libs['h'], _libs['k']

    def _open(path, access):
        _s, _h, k = _L()
        h = k.CreateFileW(path, access, 3, None, 3, 0, None)
        if h in (None, INVALID):
            return None, ctypes.get_last_error()
        return h, 0

    def _paths():
        s, h, _k = _L()
        g = GUID(); h.HidD_GetHidGuid(ctypes.byref(g))
        hdev = s.SetupDiGetClassDevsW(ctypes.byref(g), None, None, 0x12)
        out, i = [], 0
        if not hdev or hdev == INVALID:
            return out
        try:
            while i < 512:
                d = SP_DEVICE_INTERFACE_DATA(); d.cbSize = ctypes.sizeof(d)
                if not s.SetupDiEnumDeviceInterfaces(hdev, None, ctypes.byref(g), i, ctypes.byref(d)):
                    break
                i += 1
                need = wt.DWORD()
                s.SetupDiGetDeviceInterfaceDetailW(hdev, ctypes.byref(d), None, 0, ctypes.byref(need), None)
                if not need.value:
                    continue
                buf = ctypes.create_string_buffer(need.value + 8)
                ctypes.cast(buf, ctypes.POINTER(wt.DWORD))[0] = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
                if s.SetupDiGetDeviceInterfaceDetailW(hdev, ctypes.byref(d), buf, need, None, None):
                    out.append(ctypes.wstring_at(ctypes.addressof(buf) + 4))
        finally:
            s.SetupDiDestroyDeviceInfoList(hdev)
        return out

    def _probe(path):
        """-> Device oder None (kein Joystick). Der PreparsedData-Zeiger bleibt fuer das Live-Lesen erhalten."""
        _s, hid, k = _L()
        h, err = _open(path, 0)
        if not h:
            return None
        keep = False
        pp = ctypes.c_void_p()
        try:
            if not hid.HidD_GetPreparsedData(h, ctypes.byref(pp)):
                return None
            caps = HIDP_CAPS(); hid.HidP_GetCaps(pp, ctypes.byref(caps))
            if caps.UsagePage != 1 or caps.Usage not in (4, 5, 8):
                return None
            sbuf = ctypes.create_unicode_buffer(256)
            name = sbuf.value if hid.HidD_GetProductString(h, sbuf, 512) else ""
            at = HIDD_ATTRIBUTES(); at.Size = ctypes.sizeof(at); hid.HidD_GetAttributes(h, ctypes.byref(at))
            dev = Device(name or "HID-Gamecontroller", "%04X" % at.VendorID, "%04X" % at.ProductID, path)
            dev.report_len = caps.InputReportByteLength
            n = wt.USHORT(caps.NumberInputValueCaps)
            vc = (HIDP_VALUE_CAPS * max(1, n.value))()
            if n.value:
                hid.HidP_GetValueCaps(0, vc, ctypes.byref(n), pp)
            raw, rids = [], set()
            for c in vc[:n.value]:
                rids.add(c.ReportID)
                us = range(c.UsageMin, c.UsageMax + 1) if c.IsRange else [c.UsageMin]
                for j, u in enumerate(us):
                    e = dict(page=c.UsagePage, usage=u, lc=c.LinkCollection, min=c.LogicalMin, max=c.LogicalMax,
                             bits=c.BitSize, idx=c.DataIndexMin + j)
                    if c.UsagePage == 1 and u == HAT_USAGE:
                        dev.hats.append(e)
                    elif (c.UsagePage == 1 and (u in GD_AXIS or u in GD_SLIDER)) or \
                         (c.UsagePage == 2 and (u == SIM_RUDDER or u in SIM_SLIDERS)):
                        raw.append(e)
            dev.axes = assign_axis_names(raw)
            nb = wt.USHORT(caps.NumberInputButtonCaps)
            bc = (HIDP_BUTTON_CAPS * max(1, nb.value))()
            if nb.value:
                hid.HidP_GetButtonCaps(0, bc, ctypes.byref(nb), pp)
            mx, lcs = 0, set()
            for c in bc[:nb.value]:
                if c.UsagePage == 9:
                    rids.add(c.ReportID); lcs.add(c.LinkCollection)
                    mx = max(mx, c.UsageMax if c.IsRange else c.UsageMin)
            dev.buttons, dev.btn_lcs = mx, sorted(lcs) or [0]
            dev.report_ids = sorted(rids)
            dev._pp = pp.value
            keep = True
            return dev
        finally:
            if not keep and pp.value:
                hid.HidD_FreePreparsedData(pp)
            k.CloseHandle(h)

    def _parse(dev, buf, ln):
        _s, hid, _k = _L()
        pp = ctypes.c_void_p(dev._pp)
        v = wt.ULONG()
        got = False
        for a in dev.axes:
            if hid.HidP_GetUsageValue(0, a["page"], a["lc"], a["usage"], ctypes.byref(v), pp, buf, ln) == HIDP_STATUS_SUCCESS:
                x = v.value
                lo, hi, bits = a["min"], a["max"], a["bits"] or 16
                if lo < 0 and x >= (1 << (bits - 1)):
                    x -= 1 << bits
                if hi <= lo:
                    lo, hi = 0, (1 << bits) - 1
                dev.values[a["name"]] = min(1.0, max(0.0, (x - lo) / float(hi - lo)))
                got = True
        for i, hc in enumerate(dev.hats):
            if hid.HidP_GetUsageValue(0, 1, hc["lc"], HAT_USAGE, ctypes.byref(v), pp, buf, ln) == HIDP_STATUS_SUCCESS:
                dev.hat_dirs[i + 1] = hat_direction(v.value, hc["min"], hc["max"]); got = True
        if dev.buttons:
            pressed, ok = set(), False
            for lc in dev.btn_lcs:
                cnt = wt.ULONG(max(dev.buttons, 1))
                arr = (wt.USHORT * cnt.value)()
                if hid.HidP_GetUsages(0, 9, lc, arr, ctypes.byref(cnt), pp, buf, ln) == HIDP_STATUS_SUCCESS:
                    pressed.update(arr[:cnt.value]); ok = True
            if ok:
                dev.pressed = pressed; got = True
        if got:
            dev.updated = time.time()

    def _reader(dev, stop):
        _s, hid, k = _L()
        h, err = _open(dev.path, GENERIC_READ)
        if not h:
            dev.error = ("err_live_open", {"err": err, "extra": ("err_access", {}) if err == 5 else ""})
            return
        dev.live = True
        ln = max(1, dev.report_len)
        buf = ctypes.create_string_buffer(ln)
        try:
            for rid in dev.report_ids or [0]:      # Anfangszustand, falls das Geraet nur bei Aenderung sendet
                ctypes.memset(buf, 0, ln); buf[0] = bytes([rid & 0xFF])
                try:
                    if hid.HidD_GetInputReport(h, buf, ln):
                        _parse(dev, buf, ln)
                except Exception:
                    pass
            n = wt.DWORD()
            while not stop.is_set():
                if not k.ReadFile(h, buf, ln, ctypes.byref(n), None):
                    dev.error = ("err_lost", {"err": ctypes.get_last_error()})
                    dev.live = False
                    break
                if n.value:
                    _parse(dev, buf, ln)
        except Exception as ex:
            dev.error = ("err_read", {"ex": ex}); dev.live = False
        finally:
            k.CloseHandle(h)

    # ---------------------------------------------------------------- DirectInput
    class DIDEVICEINSTANCEW(ctypes.Structure):
        _fields_ = [('dwSize', wt.DWORD), ('guidInstance', GUID), ('guidProduct', GUID),
                    ('dwDevType', wt.DWORD), ('tszInstanceName', wt.WCHAR * 260),
                    ('tszProductName', wt.WCHAR * 260), ('guidFFDriver', GUID),
                    ('wUsagePage', wt.WORD), ('wUsage', wt.WORD)]

    IID_IDirectInput8W = "{BF798031-483A-4DA2-AA99-5D64ED369700}"
    DI8DEVCLASS_GAMECTRL = 4
    DIEDFL_ATTACHEDONLY = 0x00000001
    DIRECTINPUT_VERSION = 0x0800

    def _guid_str(g):
        d4 = "".join("%02X" % b for b in g.Data4)
        return "{%08X-%04X-%04X-%s-%s}" % (g.Data1, g.Data2, g.Data3, d4[:4], d4[4:])

    def _guid_vidpid(g):
        s = (g or "").strip("{} ").upper()
        m = re.match(r"([0-9A-F]{8})-0000-0000-0000-504944564944$", s)
        if not m:
            return None
        d1 = m.group(1)
        return d1[4:], d1[:4]

    def _dinput_enum(cls=DI8DEVCLASS_GAMECTRL):
        """DirectInput8-Enumeration der angeschlossenen Gamecontroller in Geraetereihenfolge.
        Genau diese Reihenfolge vergibt Star Citizen die jsN-Nummern."""
        import uuid
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        d = ctypes.WinDLL('dinput8', use_last_error=True)
        k.GetModuleHandleW.restype = ctypes.c_void_p
        k.GetModuleHandleW.argtypes = [wt.LPCWSTR]
        d.DirectInput8Create.restype = ctypes.c_long
        d.DirectInput8Create.argtypes = [ctypes.c_void_p, wt.DWORD, ctypes.POINTER(GUID),
                                         ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p]
        iid = GUID.from_buffer_copy(uuid.UUID(IID_IDirectInput8W).bytes_le)
        p = ctypes.c_void_p()
        if d.DirectInput8Create(k.GetModuleHandleW(None), DIRECTINPUT_VERSION, ctypes.byref(iid),
                                ctypes.byref(p), None) != 0 or not p.value:
            return []
        out = []
        CB = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.POINTER(DIDEVICEINSTANCEW), ctypes.c_void_p)

        def cb(info, _ref):
            i = info.contents
            out.append(dict(index=len(out) + 1, name=i.tszProductName or i.tszInstanceName,
                            guid=_guid_str(i.guidProduct)))
            return 1

        f = CB(cb)
        vt = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        try:
            enum = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wt.DWORD, CB, ctypes.c_void_p,
                                      wt.DWORD)(vt[4])
            enum(p, cls, f, None, DIEDFL_ATTACHEDONLY)
        finally:
            ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vt[2])(p)   # Release
        for e in out:
            vp = _guid_vidpid(e["guid"])
            e["vid"], e["pid"] = vp if vp else ("", "")
        return out

    def enumerate_devices():
        devs = []
        try:
            paths = _paths()
        except Exception:
            return devs
        for p in paths:
            try:
                d = _probe(p)
                if d:
                    devs.append(d)
            except Exception:
                continue
        return devs
else:
    def enumerate_devices():
        return []

    def _reader(dev, stop):
        dev.error = ("err_windows_only", {})


def dinput_devices(cls=None):
    """Angeschlossene Gamecontroller in DirectInput-Reihenfolge (= jsN-Vergabe von Star Citizen).
    -> Liste dicts: index (1-basiert), name, guid, vid, pid. Leer, wenn DirectInput nicht verfuegbar."""
    if sys.platform != "win32":
        return []
    try:
        return _dinput_enum(DI8DEVCLASS_GAMECTRL if cls is None else cls)
    except Exception:
        return []


# ====================================================================== Demo
DEMO_DEVICES = [
    ("LEFT VPC Stick WarBRD", "3344", "80CB", ["x", "y", "z", "slider1"], 31, 2),
    ("Throttle - HOTAS Warthog", "044F", "0404", ["x", "y", "z", "rotx", "roty", "rotz", "slider1"], 32, 1),
    ("RIGHT VPC Stick MT-50CM2", "3344", "4136", ["x", "y", "z", "rotx", "roty"], 39, 2),
    ("RIGHT VPC Panel #2", "3344", "425A", ["rotx", "roty"], 48, 0),
    ("Saitek Pro Flight Combat Rudder Pedals", "06A3", "0764", ["x", "y", "rotz"], 0, 0),
]


def _demo_devices():
    out = []
    for name, vid, pid, axes, nb, nh in DEMO_DEVICES:
        d = Device(name, vid, pid, f"demo:{vid}:{pid}")
        d.axes = [dict(name=a, usage=0, page=1, lc=0, min=0, max=65535, bits=16) for a in axes]
        d.buttons, d.hats, d.live = nb, [dict(lc=0, min=0, max=7, usage=HAT_USAGE)] * nh, True
        out.append(d)
    return out


def _demo_loop(devs, stop):
    t0 = time.time()
    while not stop.is_set():
        t = time.time() - t0
        for di, d in enumerate(devs):
            for ai, a in enumerate(d.axis_names):
                base = 0.5 if not a.startswith("slider") else 0.3
                active = int(t / 3.0) % max(1, len(d.axis_names)) == ai and di % 2 == int(t / 3.0) % 2
                amp = 0.42 if active else 0.015
                d.values[a] = min(1, max(0, base + amp * math.sin(t * (2.2 + ai * 0.3) + di)))
            d.pressed = {((int(t * 1.5) + di * 3) % d.buttons) + 1} if d.buttons and int(t * 2) % 3 == 0 else set()
            for h in range(len(d.hats)):
                d.hat_dirs[h + 1] = {("up", "right", "down", "left")[int(t) % 4]} if int(t) % 5 == 0 else None
            d.updated = time.time()
        time.sleep(0.03)


# ====================================================================== Backend
class Backend:
    def __init__(self, demo=None):
        self.demo = os.environ.get("SCJM_DEMO") == "1" if demo is None else demo
        self.devices = []
        self.error = ""
        self._stop = threading.Event()
        self._threads = []

    def start(self):
        self.stop()
        self._stop = threading.Event()
        try:
            self.devices = _demo_devices() if self.demo else enumerate_devices()
        except Exception as ex:
            self.devices, self.error = [], ("err_devices", {"ex": ex})
        # gleiche VID/PID mehrfach (z.B. zwei identische Geraete / mehrere Collections) kennzeichnen
        seen = {}
        for d in self.devices:
            k = (d.vid, d.pid); seen[k] = seen.get(k, 0) + 1
            d.dup_index = seen[k]
        if self.demo:
            th = threading.Thread(target=_demo_loop, args=(self.devices, self._stop), daemon=True)
            th.start(); self._threads = [th]
        else:
            for d in self.devices:
                th = threading.Thread(target=self._safe_reader, args=(d,), daemon=True)
                th.start(); self._threads.append(th)
        return self.devices

    def _safe_reader(self, d):
        try:
            _reader(d, self._stop)
        except Exception as ex:
            d.error = ("err_live_na", {"ex": ex}); d.live = False

    def stop(self):
        self._stop.set()
        self._threads = []

    def snapshot(self):
        return [d.snapshot() for d in self.devices]


class Detector:
    """Erkennt die bewegte Achse bzw. den gedrueckten Knopf/Hat gegenueber einem Ausgangszustand."""
    def __init__(self, backend, want):
        self.backend, self.want = backend, want   # want: 'axis' oder 'button'
        self.base = backend.snapshot()
        self.lo = [dict(v) for v, _b, _h in self.base]
        self.hi = [dict(v) for v, _b, _h in self.base]

    def poll(self, axis_threshold=0.3):
        """-> (device_index, key) oder None."""
        snap = self.backend.snapshot()
        best = None
        for i, (vals, btn, hats) in enumerate(snap):
            if i >= len(self.base):
                break
            if self.want == "axis":
                for a, v in vals.items():
                    lo = self.lo[i].setdefault(a, v); hi = self.hi[i].setdefault(a, v)
                    self.lo[i][a], self.hi[i][a] = min(lo, v), max(hi, v)
                    span = self.hi[i][a] - self.lo[i][a]
                    if span >= axis_threshold and (best is None or span > best[0]):
                        best = (span, i, a)
            else:
                new = sorted(btn - self.base[i][1])
                if new:
                    return i, f"button{new[0]}"
                for h, dirs in hats.items():
                    if dirs and dirs != self.base[i][2].get(h):
                        d = sorted(dirs)[0] if len(dirs) == 1 else None
                        if d:
                            return i, f"hat{h}_{d}"
        return (best[1], best[2]) if best else None


if __name__ == "__main__":
    import json
    for d in enumerate_devices():
        print(json.dumps(dict(name=d.name, vid=d.vid, pid=d.pid, axes=d.axis_names, buttons=d.buttons,
                              hats=len(d.hats), path=d.path), ensure_ascii=False))
