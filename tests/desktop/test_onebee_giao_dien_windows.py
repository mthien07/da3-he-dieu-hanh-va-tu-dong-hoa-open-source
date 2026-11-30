#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Dương Minh Thiện, HTX OneBee
"""Kiểm thử nhanh cho giao diện kiểu Windows (role theme + office): file override gsettings, ghim ứng dụng, Ribbon LibreOffice.
Không cần Cinnamon/LibreOffice thật. Chạy: python3 -m unittest"""
import configparser
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
THEME_FILES = os.path.join(HERE, "../../desktop/ansible/roles/theme/files")
ROLES = os.path.join(HERE, "../../desktop/ansible/roles")
OVERRIDE = os.path.join(ROLES, "theme/files/zz_onebee-windows-layout.gschema.override")
PIN_JSON = os.path.join(ROLES, "theme/files/grouped-window-list-settings-override.json")
LAUNCHER = os.path.join(ROLES, "theme/files/onebee-mo-tro-ly-ai")
THEME_TASKS = os.path.join(ROLES, "theme/tasks/main.yml")
RIBBON_XCD = os.path.join(ROLES, "office/files/onebee-office-ribbon.xcd")
VI_DEFAULTS = os.path.join(ROLES, "vietnamese/defaults/main.yml")
VI_TASKS = os.path.join(ROLES, "vietnamese/tasks/main.yml")
PHIEN_TASKS = os.path.join(ROLES, "theme/tasks/phien-lam-viec.yml")
MINTUPDATE_TASKS = os.path.join(ROLES, "updates/tasks/mintupdate.yml")
CALENDAR_JSON = os.path.join(ROLES, "theme/files/calendar-settings-override.json")
MENU_JSON = os.path.join(ROLES, "theme/files/menu-settings-override.json")

# Chỉ những khóa này được phép có trong override: schema:khóa -> kiểu GVariant (đã đối chiếu với gói cinnamon-desktop-data,
# cinnamon, nemo trên Mint 22.x; khóa thêm 19/10/2026 đối chiếu mã nguồn nhánh master.mint22 của cinnamon, cinnamon-desktop, nemo:
# panel-run-dialog, area-screenshot-clip, app-menu-label, icon-theme, org.nemo.preferences — click-policy là enum, giả lập bằng "s"). Khóa sai tên/sai schema bị glib-compile-schemas bỏ qua lặng lẽ → phải bắt ở đây.
ALLOWLIST = {
    "org.cinnamon.desktop.wm.preferences": {"button-layout": "s"},
    "org.cinnamon.desktop.keybindings.wm": {"show-desktop": "as", "panel-run-dialog": "as"},
    "org.cinnamon.desktop.keybindings.media-keys": {"home": "as", "screensaver": "as", "area-screenshot-clip": "as"},
    "org.cinnamon.desktop.keybindings": {"looking-glass-keybinding": "as"},
    "org.nemo.desktop": {"computer-icon-visible": "b", "trash-icon-visible": "b", "home-icon-visible": "b"},
    "org.cinnamon": {"app-menu-icon-name": "s", "app-menu-label": "s", "favorite-apps": "as"},
    "org.cinnamon.desktop.interface": {"icon-theme": "s"},
    "org.nemo.preferences": {"show-hidden-files": "b", "click-policy": "s"},
}
APPS_VAN_PHONG = {"firefox.desktop", "libreoffice-writer.desktop", "libreoffice-calc.desktop",
                  "libreoffice-impress.desktop", "nemo.desktop", "onebee-tro-ly-ai.desktop"}


def doc_override():
    cp = configparser.RawConfigParser(strict=True)
    cp.optionxform = str  # giữ nguyên chữ hoa/thường của khóa
    with open(OVERRIDE, encoding="utf-8") as f:
        cp.read_file(f)
    return cp


class FileOverrideGsettings(unittest.TestCase):
    def test_chi_co_schema_va_khoa_trong_danh_sach_cho_phep(self):
        cp = doc_override()
        self.assertEqual(set(cp.sections()), set(ALLOWLIST))
        for schema in cp.sections():
            self.assertEqual(set(cp[schema]), set(ALLOWLIST[schema]), schema)

    def test_gia_tri_dung_nhu_thiet_ke(self):
        cp = doc_override()
        self.assertEqual(cp["org.cinnamon.desktop.wm.preferences"]["button-layout"], "':minimize,maximize,close'")
        self.assertEqual(cp["org.cinnamon.desktop.keybindings.wm"]["show-desktop"], "['<Super>d']")
        keys = cp["org.cinnamon.desktop.keybindings.media-keys"]
        self.assertIn("'<Super>e'", keys["home"])
        self.assertIn("'<Super>l'", keys["screensaver"])
        self.assertIn("'<Control><Alt>l'", keys["screensaver"])  # giữ phím khóa màn hình cũ của Mint
        for icon in ("computer", "trash", "home"):
            self.assertEqual(cp["org.nemo.desktop"][f"{icon}-icon-visible"], "true")

    def test_phim_windows_bo_sung_va_giu_phim_cu_cua_mint(self):
        cp = doc_override()
        run = cp["org.cinnamon.desktop.keybindings.wm"]["panel-run-dialog"]
        self.assertIn("'<Super>r'", run)
        self.assertIn("'<Alt>F2'", run)
        # Win+Shift+S chụp vùng vào clipboard như Windows (gnome-screenshot --area --clipboard), giữ Ctrl+Shift+Print của Mint
        chup = cp["org.cinnamon.desktop.keybindings.media-keys"]["area-screenshot-clip"]
        self.assertIn("'<Super><Shift>s'", chup)
        self.assertIn("'<Control><Shift>Print'", chup)
        self.assertNotIn("area-screenshot", cp["org.cinnamon.desktop.keybindings.media-keys"])  # Shift+Print giữ mặc định (ra file)

    def test_menu_bat_dau_logo_va_chu_bieu_tuong_vang_nemo(self):
        cp = doc_override()
        self.assertEqual(cp["org.cinnamon"]["app-menu-icon-name"], "'onebee-logo'")
        self.assertEqual(cp["org.cinnamon"]["app-menu-label"], "'Bắt đầu'")
        self.assertEqual(cp["org.cinnamon.desktop.interface"]["icon-theme"], "'Mint-Y-Sand'")
        self.assertEqual(cp["org.nemo.preferences"]["show-hidden-files"], "false")
        self.assertEqual(cp["org.nemo.preferences"]["click-policy"], "'double'")

    def test_win_l_nhuong_tu_looking_glass(self):
        # Super+L mặc định của Cinnamon là Looking Glass: nếu không tháo, hai chức năng tranh cùng một phím
        self.assertEqual(doc_override()["org.cinnamon.desktop.keybindings"]["looking-glass-keybinding"], "@as []")

    def test_phim_tat_khong_trung_nhau(self):
        cp = doc_override()
        dung = {}
        # Mọi phím trong override + phím tùy chỉnh Ctrl+Shift+Esc (dconf); thêm phím mặc định Cinnamon dễ đụng (master.mint22)
        phim_goc = {"<Control><Alt>Escape": "restart-cinnamon", "<Shift><Super>space": "switch-input-source-backward",
                    "<Shift>Print": "area-screenshot", "Print": "screenshot"}
        dung = dict(phim_goc)
        nguon = [(s, k) for s in ALLOWLIST if "keybindings" in s for k in ALLOWLIST[s]]
        for schema, khoa in nguon:
            for phim in re.findall(r"'([^']+)'", cp[schema][khoa]):
                self.assertNotIn(phim, dung, f"{phim} gán cho cả {dung.get(phim)} và {schema}.{khoa}")
                dung[phim] = f"{schema}.{khoa}"
        with open(THEME_TASKS, encoding="utf-8") as f:
            tac_vu = re.search(r"binding=\[(.*)\]", f.read()).group(1)
        for phim in re.findall(r"'([^']+)'", tac_vu.replace("<Primary>", "<Control>")):
            self.assertNotIn(phim, dung, f"{phim} (Quản lý tác vụ) trùng {dung.get(phim)}")

    def test_ghim_menu_bat_dau_la_ung_dung_van_phong(self):
        ds = re.findall(r"'([^']+\.desktop)'", doc_override()["org.cinnamon"]["favorite-apps"])
        self.assertEqual(ds[0], "onebee-trung-tam.desktop")
        ghim = set(ds)
        self.assertTrue(APPS_VAN_PHONG <= ghim, APPS_VAN_PHONG - ghim)

    @unittest.skipUnless(shutil.which("glib-compile-schemas"), "máy không có glib-compile-schemas")
    def test_bien_dich_nghiem_ngat_voi_schema_gia_lap(self):
        """Dựng schema giả đúng tên + kiểu khóa theo danh sách cho phép, biên dịch --strict: bắt sai kiểu/giá trị cú pháp."""
        with tempfile.TemporaryDirectory() as tmp:
            for i, (schema, khoa) in enumerate(ALLOWLIST.items()):
                keys = "".join(f'<key name="{k}" type="{t}"><default>{self.mac_dinh(t)}</default></key>' for k, t in khoa.items())
                with open(os.path.join(tmp, f"{i}.gschema.xml"), "w", encoding="utf-8") as f:
                    f.write(f'<schemalist><schema id="{schema}">{keys}</schema></schemalist>')
            shutil.copy(OVERRIDE, tmp)
            r = subprocess.run(["glib-compile-schemas", "--strict", "--dry-run", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)

    @staticmethod
    def mac_dinh(kieu):
        return {"s": "''", "as": "[]", "b": "false"}[kieu]


class GhimThanhTacVu(unittest.TestCase):
    def test_json_hop_le_va_ghi_de_chi_gia_tri_mac_dinh(self):
        with open(PIN_JSON, encoding="utf-8") as f:
            data = json.load(f)
        # override-props: chỉ thay thuộc tính nêu ra, giữ nguyên kiểu/mô tả của khóa gốc trong applet
        self.assertEqual(list(data), ["pinned-apps", "show-thumbnails", "enable-hover-peek"])
        for khoa in ("show-thumbnails", "enable-hover-peek"):  # xem trước cửa sổ khi rê chuột như Windows
            self.assertEqual(data[khoa], {"override-props": True, "default": True})
        self.assertIs(data["pinned-apps"]["override-props"], True)
        self.assertEqual(set(data["pinned-apps"]["default"]), APPS_VAN_PHONG)

    def test_thu_tu_ghim_nemo_truoc_trinh_duyet_roi_van_phong(self):
        with open(PIN_JSON, encoding="utf-8") as f:
            ghim = json.load(f)["pinned-apps"]["default"]
        self.assertEqual(ghim[:2], ["nemo.desktop", "firefox.desktop"])
        self.assertEqual(ghim[-1], "onebee-tro-ly-ai.desktop")

    def test_role_dinh_nghia_muc_menu_tro_ly_ai_ma_thanh_tac_vu_ghim(self):
        with open(THEME_TASKS, encoding="utf-8") as f:
            tasks = f.read()
        self.assertIn("/usr/share/applications/onebee-tro-ly-ai.desktop", tasks)
        self.assertIn("Exec=onebee-mo-tro-ly-ai", tasks)


class LogoVaPhimTacVu(unittest.TestCase):
    def test_role_cai_logo_svg_va_png_48(self):
        with open(THEME_TASKS, encoding="utf-8") as f:
            tasks = f.read()
        ET.parse(os.path.join(THEME_FILES, "onebee-logo.svg"))  # SVG hợp lệ
        with open(os.path.join(THEME_FILES, "onebee-logo-48.png"), "rb") as f:
            dau = f.read(24)
        self.assertEqual(dau[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(dau[16:20], "big"), int.from_bytes(dau[20:24], "big")), (48, 48))
        self.assertIn("hicolor/{{ item.thu_muc }}/apps", tasks)
        self.assertIn("gtk-update-icon-cache", tasks)
        self.assertIn("Icon=onebee-logo", tasks)

    def test_ctrl_shift_esc_qua_dconf_he_thong(self):
        with open(THEME_TASKS, encoding="utf-8") as f:
            tasks = f.read()
        # Tên phải đúng dạng customN: trang Bàn phím của Cài đặt Cinnamon làm int(entry.replace("custom", ""))
        ten = re.search(r"custom-list=\['([^']+)'\]", tasks).group(1)
        self.assertRegex(ten, r"^custom[0-9]+$")
        int(ten.replace("custom", ""))
        self.assertIn(f"[org/cinnamon/desktop/keybindings/custom-keybindings/{ten}]", tasks)
        self.assertIn("command='gnome-system-monitor'", tasks)
        self.assertIn("binding=['<Primary><Shift>Escape']", tasks)
        self.assertIn("system-db:local", tasks)
        self.assertIn("dconf update", tasks)


class LenhMoTroLyAi(unittest.TestCase):
    def test_cu_phap_bash(self):
        r = subprocess.run(["bash", "-n", LAUNCHER], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def chay(self, noi_dung_conf):
        with tempfile.TemporaryDirectory() as tam:
            conf = os.path.join(tam, "ho-tro.conf")
            if noi_dung_conf is not None:
                with open(conf, "w", encoding="utf-8") as f:
                    f.write(noi_dung_conf)
            moi_truong = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
            moi_truong["ONEBEE_HO_TRO_CONF"] = conf
            return subprocess.run(["bash", LAUNCHER, "--in-dia-chi"], capture_output=True, text=True, env=moi_truong, timeout=30)

    def test_mo_thang_khu_tro_ly_cua_so_dieu_hanh(self):
        r = self.chay("# Quản lý bởi OneBee OS\nHO_TRO_URL=https://box.kiem-thu.onebee.internal/so-dieu-hanh/\n")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "https://box.kiem-thu.onebee.internal/so-dieu-hanh/?khu=tro-ly")

    def test_may_chua_noi_box_thi_bao_tieng_viet_khong_nhac_lenh(self):
        for noi_dung in (None, "", "HO_TRO_URL=\n", "HO_TRO_URL=http://box.x.onebee.internal/so-dieu-hanh/\n",
                         "HO_TRO_URL=https://evil.example/so-dieu-hanh/\n", "HO_TRO_URL=https://box.x.onebee.internal/so-dieu-hanh/;reboot\n",
                         "HO_TRO_URL=https://box.x.onebee.internal/khac/\n"):
            r = self.chay(noi_dung)
            self.assertNotEqual(r.returncode, 0, repr(noi_dung))
            self.assertEqual(r.stdout, "", repr(noi_dung))
            self.assertIn("Máy chưa nối được OneBee Box", r.stderr)
            self.assertIn("Kiểm tra máy", r.stderr)
        with open(LAUNCHER, encoding="utf-8") as f:
            ma = f.read()
        self.assertNotIn("hoi ", ma.split("set -uo pipefail", 1)[1])   # nhân viên không phải gõ lệnh
        self.assertNotIn("eval", ma)


class RibbonLibreOffice(unittest.TestCase):
    def test_xcd_dat_tabbed_cho_writer_calc_impress(self):
        goc = ET.parse(RIBBON_XCD).getroot()
        oor = "{http://openoffice.org/2001/registry}"
        comp = goc.find(f"{oor}component-data")
        self.assertEqual(comp.get(f"{oor}name"), "ToolbarMode")
        self.assertEqual(comp.get(f"{oor}package"), "org.openoffice.Office.UI")
        ung_dung = {}
        for node in comp.find("node").findall("node"):
            prop = node.find("prop")
            ung_dung[node.get(f"{oor}name")] = (prop.get(f"{oor}name"), prop.find("value").text)
        # Active là CommandArg của chế độ Tabbed ("notebookbar.ui"), không phải tên nút "Tabbed" (ghi "Tabbed" thì vẫn mở thanh công cụ cũ)
        self.assertEqual(ung_dung, {a: ("Active", "notebookbar.ui") for a in ("Writer", "Calc", "Impress")})

    def test_nap_sau_cac_module_goc(self):
        goc = ET.parse(RIBBON_XCD).getroot()
        self.assertEqual({d.get("file") for d in goc.findall("dependency")}, {"main", "writer", "calc", "impress"})


def doc_yaml(duong_dan):
    with open(duong_dan, encoding="utf-8") as f:
        return yaml.safe_load(f)


def doc_json(duong_dan):
    with open(duong_dan, encoding="utf-8") as f:
        return json.load(f)


def tim_tac_vu(tac_vu, dieu_kien):
    return [t for t in tac_vu if dieu_kien(t)]


def noi_dung_tai(tac_vu, dich):
    """Nội dung `content` của task ansible.builtin.copy ghi ra đường dẫn `dich`."""
    kq = tim_tac_vu(tac_vu, lambda t: (t.get("ansible.builtin.copy") or {}).get("dest") == dich)
    assert len(kq) == 1, f"cần đúng 1 task ghi {dich}, thấy {len(kq)}"
    return kq[0]["ansible.builtin.copy"]["content"]


class PhienLamViecMint(unittest.TestCase):
    """Mặc định của phiên làm việc trên Linux Mint 22.x: bộ gõ, đồng hồ, nút Bắt đầu, màn hình chào, cập nhật, màn hình đăng nhập."""

    def test_bo_go_dat_ca_nguon_cua_cinnamon(self):
        mac_dinh = doc_yaml(VI_DEFAULTS)
        self.assertEqual(set(mac_dinh["onebee_ibus_sources"]), {"bamboo", "unikey"})
        nguon = mac_dinh["onebee_ibus_sources"]["bamboo"]
        self.assertTrue(nguon.startswith("[('ibus', 'Bamboo')"), nguon)
        self.assertIn("('ibus', 'BambooUs')", nguon)
        self.assertTrue(mac_dinh["onebee_ibus_engines"]["bamboo"].startswith("['Bamboo'"))
        noi_dung = noi_dung_tai(doc_yaml(VI_TASKS), "/usr/share/glib-2.0/schemas/zz_onebee-ibus.gschema.override")
        dong = noi_dung.splitlines()
        self.assertIn("[org.cinnamon.desktop.input-sources]", dong)
        self.assertTrue(any(d.startswith("sources=") for d in dong), noi_dung)

    def test_dong_ho_hien_ngay_kieu_viet_nam(self):
        khoa = doc_json(CALENDAR_JSON)
        self.assertEqual(set(khoa), {"use-custom-format", "custom-format", "custom-tooltip-format"})
        self.assertIs(khoa["use-custom-format"]["default"], True)
        self.assertEqual(khoa["custom-format"]["default"], "%H:%M  %d/%m/%Y")
        for ten, gia_tri in khoa.items():
            self.assertIs(gia_tri["override-props"], True, ten)

    def test_nut_bat_dau_dung_logo_onebee(self):
        khoa = doc_json(MENU_JSON)
        self.assertIs(khoa["menu-custom"]["default"], True)
        self.assertEqual(khoa["menu-icon"]["default"], "onebee-logo")
        self.assertEqual(khoa["menu-label"]["default"], "Bắt đầu")

    def test_chuyen_huong_tep_cua_goi_co_dieu_kien(self):
        tac_vu = doc_yaml(PHIEN_TASKS)
        lenh = lambda t: str(t.get("ansible.builtin.command", ""))  # noqa: E731
        them = tim_tac_vu(tac_vu, lambda t: "dpkg-divert" in lenh(t) and "--add" in lenh(t))
        self.assertTrue(them, "thiếu task chuyển hướng bằng dpkg-divert --add")
        for t in them:
            self.assertIn("when", t, t.get("name"))
        duong_dan = set()
        for t in tac_vu:
            if "dpkg-divert" in lenh(t) and isinstance(t.get("loop"), list):
                duong_dan.update(t["loop"])
        self.assertEqual(duong_dan, {
            "/etc/xdg/autostart/mintwelcome.desktop",
            "/etc/xdg/autostart/mintreport.desktop",
            "/usr/share/cinnamon/applets/menu@cinnamon.org/settings-override.json",
        })

    def test_cap_nhat_khong_tu_bat_cua_so(self):
        noi_dung = noi_dung_tai(doc_yaml(PHIEN_TASKS), "/usr/share/glib-2.0/schemas/zz_onebee-updates.gschema.override")
        dong = noi_dung.splitlines()
        for mong_doi in ("[com.linuxmint.updates]", "show-welcome-page=false", "hide-systray=true",
                         "tracker-disable-notifications=true"):
            self.assertIn(mong_doi, dong)

    def test_timer_don_goi_thua_chi_bat_khi_co(self):
        tac_vu = doc_yaml(MINTUPDATE_TASKS)
        kiem_tra = tim_tac_vu(tac_vu, lambda t: (t.get("ansible.builtin.stat") or {}).get("path")
                              == "/usr/lib/systemd/system/mintupdate-automation-autoremove.timer")
        self.assertEqual(len(kiem_tra), 1)
        dang_ky = kiem_tra[0]["register"]
        bat_timer = tim_tac_vu(tac_vu, lambda t: "systemctl" in str(t.get("ansible.builtin.command", "")))
        self.assertEqual(len(bat_timer), 2)
        for t in bat_timer:
            vong = t["loop"]
            if isinstance(vong, list):
                self.assertNotIn("mintupdate-automation-autoremove.timer", vong, t["name"])
            else:
                self.assertIn(dang_ky, vong, t["name"])

    def test_man_hinh_dang_nhap_dung_hinh_nen_onebee(self):
        tac_vu = doc_yaml(PHIEN_TASKS)
        kq = tim_tac_vu(tac_vu, lambda t: (t.get("ansible.builtin.copy") or {}).get("dest") == "/etc/lightdm/slick-greeter.conf")
        self.assertEqual(len(kq), 1)
        copy = kq[0]["ansible.builtin.copy"]
        self.assertIs(copy["force"], False)
        dong = copy["content"].splitlines()
        self.assertIn("[Greeter]", dong)
        self.assertTrue(any(d.startswith("background=") and d.endswith("onebee-wallpaper.png") for d in dong), copy["content"])
        self.assertIn("draw-user-backgrounds=false", dong)


if __name__ == "__main__":
    unittest.main()
