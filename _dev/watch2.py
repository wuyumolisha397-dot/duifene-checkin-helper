# -*- coding: utf-8 -*-
"""探针二：用 isnowcheckin 当触发器，活动期间高频读大屏页。

用法: python _dev/watch2.py [秒数] [courseid]
只读：不发起、不签到、不删除。
"""
import sys, os, time, io

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DUIFENE_LOG_DIR",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from bs4 import BeautifulSoup
import duifene_v3 as d

DUR = int(sys.argv[1]) if len(sys.argv) > 1 else 180
CID = sys.argv[2] if len(sys.argv) > 2 else "298803"

d.Auth.load()


def ts():
    return time.strftime("%H:%M:%S")


def board():
    r = d.session.post(d.HOST + "/_CheckIn/PC/TeachCheckIn.aspx",
                       data="courseid=%s&moduleid=7&classtype=1" % CID,
                       headers={**d.FORM_H, "Referer": d.HOST + "/_CheckIn/PC/TeachCheckInList.aspx"},
                       timeout=8, allow_redirects=False)
    t = r.text or ""
    soup = BeautifulSoup(t, "html.parser")
    f = {}
    for e in soup.find_all("input"):
        i = e.get("id") or ""
        if i.startswith("HF"):
            f[i] = e.get("value") or ""
    return r, f


print("观察 %d 秒（courseid=%s）" % (DUR, CID), flush=True)
t0 = time.time()
last = None
dumped = False
while time.time() - t0 < DUR:
    try:
        r = d.session.post(d.HOST + "/_CheckIn/CheckIn.ashx",
                           data={"action": "isnowcheckin", "cid": CID},
                           headers={**d.FORM_H, "X-Requested-With": "XMLHttpRequest",
                                    "Referer": d.HOST + "/_CheckIn/MB/TeachCheckInAdd.aspx"},
                           timeout=8)
        alive = '"msg":1' in (r.text or "").replace(" ", "")
    except Exception as ex:
        print("%s  isnowcheckin 异常 %s" % (ts(), ex), flush=True)
        time.sleep(1.0)
        continue

    if alive:
        try:
            rb, f = board()
            cur = (f.get("HFChecktype"), f.get("HFCheckInID"), f.get("HFCheckCodeKey"),
                   f.get("HFCheckCodePinyin"), f.get("HFSeconds"), rb.status_code,
                   (rb.headers.get("Location") or ""))
            print("%s  ★活动进行中 大屏: HTTP=%s type=%r ciid=%r 码=%r 拼音=%r 剩余=%r %s" %
                  (ts(), cur[5], cur[0], cur[1], cur[2], cur[3], cur[4],
                   ("→" + cur[6][:40]) if cur[6] else ""), flush=True)
            if not dumped and cur[0] not in ("", "0", None):
                p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "board_live.html")
                io.open(p, "w", encoding="utf-8").write(rb.text or "")
                print("%s  已存页面 -> %s" % (ts(), p), flush=True)
                dumped = True
            last = cur
        except Exception as ex:
            print("%s  大屏异常 %s" % (ts(), ex), flush=True)
    else:
        print("%s  没有进行中的签到" % ts(), flush=True)
    time.sleep(1.0)

print("观察结束；最后状态 %s" % (last,), flush=True)
