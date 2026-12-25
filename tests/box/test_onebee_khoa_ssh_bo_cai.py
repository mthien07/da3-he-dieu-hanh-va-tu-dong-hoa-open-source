# SPDX-License-Identifier: MIT
"""Bộ cài không làm Box mất đường SSH vào máy trạm: chạy ansible thật với đúng các bước trích từ role.
Chạy: python3 -m unittest"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
CU, MOI = "ssh-ed25519 " + "A" * 68 + " cu", "ssh-ed25519 " + "B" * 68 + " moi"


def doc(duong_dan):
    with open(os.path.join(ROOT, duong_dan), encoding="utf-8") as f:
        return f.read()


@unittest.skipUnless(shutil.which("ansible-playbook") and shutil.which("ssh-keygen"), "cần ansible-core + openssh-client")
class KhoaSshBoCai(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = tmp.name

    def chay(self, buoc, **bien):
        tep = os.path.join(self.t, "thu.yml")
        with open(tep, "w", encoding="utf-8") as f:
            yaml.safe_dump([{"hosts": "localhost", "connection": "local", "gather_facts": False, "vars": bien, "tasks": buoc}], f, allow_unicode=True)
        return subprocess.run(["ansible-playbook", "-i", "localhost,", tep], capture_output=True, text=True, timeout=100,
                              env=dict(os.environ, LC_ALL="C.UTF-8", ANSIBLE_LOCAL_TEMP=f"{self.t}/a", ANSIBLE_REMOTE_TEMP=f"{self.t}/b", ANSIBLE_NOCOLOR="1"))

    def test_box_khong_sinh_khoa_moi_khi_khoa_da_dung_bi_mat(self):
        buoc = [b for b in yaml.safe_load(doc("box/ansible/roles/box-fleet/tasks/main.yml")) if "khóa SSH quản trị" in b["name"] and "thư mục" not in b["name"]]
        self.assertEqual(len(buoc), 3)
        for dau_vet, sinh in (((), True), (("known_hosts",), False), (("quan-tri.cu",), False), (("truoc-khoi-phuc-20261225-010101/quan-tri",), False),
                              (("quan-tri", "known_hosts", "quan-tri.cu"), None)):
            with self.subTest(dau_vet=dau_vet):
                ssh = tempfile.mkdtemp(dir=self.t)
                for d in dau_vet:
                    os.makedirs(os.path.dirname(f"{ssh}/{d}"), exist_ok=True)
                    open(f"{ssh}/{d}", "w").close()
                r = self.chay(buoc, onebee_box_ssh_dir=ssh, ansible_hostname="thu")
                self.assertEqual(r.returncode == 0, sinh is not False, r.stdout + r.stderr)
                self.assertEqual(os.path.exists(f"{ssh}/quan-tri.pub"), bool(sinh))
                if sinh is False:
                    self.assertIn("Mất khóa SSH quản trị", r.stdout)

    def test_may_tram_ghi_khoa_theo_cau_hinh_luc_ghi_khong_phai_luc_bat_dau(self):
        cau_hinh, ak = f"{self.t}/may-tram.env", f"{self.t}/authorized_keys"
        with open(cau_hinh, "w") as f:
            f.write(f'BOX_IP=192.0.2.10\nQUAN_TRI_SSH_KEY="{MOI}"\n')
        os.makedirs(f"{self.t}/roles/backup-client/tasks")
        with open(f"{self.t}/roles/backup-client/tasks/doc-cau-hinh.yml", "w", encoding="utf-8") as f:
            f.write(re.sub(r"\n    (owner|group): root", "", doc("desktop/ansible/roles/backup-client/tasks/doc-cau-hinh.yml").replace("/etc/onebee/may-tram.env", cau_hinh)))
        khoi = [b for b in yaml.safe_load(doc("desktop/ansible/roles/quan-ly-tap-trung/tasks/main.yml")) if b["name"].startswith("Cho Box vào")][0]["block"]
        i = [k for k, b in enumerate(khoi) if "authorized_keys" in str(b.get("ansible.builtin.copy", {}).get("dest"))][0]
        ghi = khoi[i]["ansible.builtin.copy"]
        ghi["dest"] = ak
        del ghi["owner"], ghi["group"]
        # Đầu bộ cài đã đọc khóa cũ; Box đổi khóa trong lúc các role khác chạy
        r = self.chay([{"ansible.builtin.set_fact": {"onebee_may_tram": {"BOX_IP": "192.0.2.10", "QUAN_TRI_SSH_KEY": CU}}}] + khoi[i - 1:i + 1])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(ak) as f:
            self.assertEqual(f.read().strip(), f'from="192.0.2.10",no-agent-forwarding,no-port-forwarding,no-X11-forwarding {MOI}')

    def test_bo_cai_may_tram_giu_khoa_trong_luc_chay_playbook(self):
        ma = doc("desktop/onebee-install.sh")
        khoa = re.search(r"exec 8>>(\S+)", ma).group(1)
        self.assertIn(f"exec 8>>{khoa}\n", doc("box/ansible/roles/box-stack/templates/onebee-box-doi-khoa.sh.j2"))
        self.assertLess(ma.index("flock -w 120 8"), ma.index("ansible-playbook site.yml"))
        self.assertIn("ansible-playbook site.yml 8>&-", ma)     # dịch vụ nền do bộ cài gọi không giữ khóa mãi


if __name__ == "__main__":
    unittest.main()
