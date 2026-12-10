# -*- coding: utf-8 -*-
"""权限自检：逐门课问一次「大屏页给不给取码」，列出哪些课能自动取码。

2026-12-10 起平台按「这门课的任课教师」判权限：
200 = 能取码（数字码/汉字/二维码可自动）；302 = 只能定位 + 手动码。

用法：python _dev/perm_check.py
只读，不发起、不签到。
"""
import sys, os, re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DUIFENE_LOG_DIR",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import duifene_v3 as d

d.Auth.load()
cs = d.Course.list()[0] or []
print("账号 uid=%s，共 %d 门课" % (d.CI.uid(), len(cs)))

ok, no = [], []
for c in cs:
    cid, name = d._s(c.get("CourseID")), (c.get("CourseName") or "")[:16]
    try:
        r = d.session.post(d.HOST + "/_CheckIn/PC/TeachCheckIn.aspx",
                           data="courseid=%s&moduleid=7&classtype=1" % cid,
                           headers={**d.FORM_H, "Referer": d.HOST + "/_CheckIn/PC/TeachCheckInList.aspx"},
                           timeout=12, allow_redirects=False)
        t = r.text or ""
        ids = set(re.findall(r'id="(HF[A-Za-z]+)"', t))
        if r.status_code == 200 and "HFChecktype" in ids:
            ok.append((name, cid))
        else:
            no.append((name, cid, r.status_code))
    except Exception as ex:
        no.append((name, cid, type(ex).__name__))

print("\n能自动取码（%d 门，说明你是任课教师/助教）：" % len(ok))
for n, c in ok: print("   ✔ %-18s %s" % (n, c))
print("\n只能定位（%d 门，取码页 302）：" % len(no))
for n, c, st in no: print("   ✘ %-18s %-8s %s" % (n, c, st))
