# -*- coding: utf-8 -*-
"""实时探针：观察「记录列表出现时刻」与「大屏 type 切换时刻」。

用法: python _dev/watch_live.py [秒数] [classid] [courseid]
每 2 秒拉一次 getstudentinlogbyday，每 3 秒读一次 PC 大屏页（不跟随跳转）。
只读，不发起、不签到、不删除。
"""
import sys, os, time, re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DUIFENE_LOG_DIR",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import duifene_v3 as d

DUR = int(sys.argv[1]) if len(sys.argv) > 1 else 180
CLID = sys.argv[2] if len(sys.argv) > 2 else "505019"
CID = sys.argv[3] if len(sys.argv) > 3 else "298803"

d.Auth.load()
print("uid=%s classid=%s courseid=%s 观察 %d 秒" % (d.CI.uid(), CLID, CID, DUR), flush=True)

def ts():
    return time.strftime("%H:%M:%S")

def board_state():
    r = d.session.post(d.HOST + "/_CheckIn/PC/TeachCheckIn.aspx",
                       data="courseid=%s&moduleid=7&classtype=1" % CID,
                       headers={**d.FORM_H, "Referer": d.HOST + "/_CheckIn/PC/TeachCheckInList.aspx"},
                       timeout=8, allow_redirects=False)
    t = r.text or ""
    f = dict(re.findall(r'<input[^>]*id="(HF[A-Za-z]+)"[^>]*?(?:value="([^"]*)")?[^>]*>', t))
    return r.status_code, (r.headers.get("Location") or ""), f.get("HFChecktype", ""), \
        f.get("HFCheckInID", ""), f.get("HFCheckCodeKey", "")

def now_checkin():
    r = d.session.post(d.HOST + "/_CheckIn/CheckIn.ashx",
                       data={"action": "isnowcheckin", "cid": CID},
                       headers={**d.FORM_H, "X-Requested-With": "XMLHttpRequest",
                                "Referer": d.HOST + "/_CheckIn/MB/TeachCheckInAdd.aspx"}, timeout=8)
    return (r.text or "").strip()[:80]

seen = set()
t0 = time.time()
i = 0
last_board = None
while time.time() - t0 < DUR:
    i += 1
    try:
        rows = d.CI.fetch(CLID)
        if rows is None:
            print("%s  拉取失败" % ts(), flush=True)
        else:
            fresh = [x for x in rows if d._s(x.get("ID")) not in seen]
            for x in sorted(fresh, key=lambda y: d._s(y.get("ID"))):
                rid = d._s(x.get("ID"))
                seen.add(rid)
                c = x.get("CreaterDate")
                try:
                    lag = (time.time() - time.mktime(time.strptime(c, d.DATE_FMT)))
                    lag = "%d 秒" % lag
                except Exception:
                    lag = "?"
                print("%s  ★新记录 %s 类型=%s 创建=%s 已过%s 状态=%s" %
                      (ts(), rid, x.get("CheckInType"), c, lag, x.get("StatusName")), flush=True)
            print("%s  列表=%d 条" % (ts(), len(rows)), flush=True)
    except Exception as ex:
        print("%s  列表异常 %s" % (ts(), ex), flush=True)

    if i % 2 == 0:
        try:
            code, loc, typ, ciid, key = board_state()
            cur = (code, typ, ciid, bool(key))
            if cur != last_board:
                print("%s  大屏: HTTP %s type=%r ciid=%r 码=%r %s" %
                      (ts(), code, typ, ciid, key, ("→" + loc[:40]) if loc else ""), flush=True)
                last_board = cur
        except Exception as ex:
            print("%s  大屏异常 %s" % (ts(), ex), flush=True)

    if i % 3 == 0:
        try:
            print("%s  isnowcheckin=%s" % (ts(), now_checkin()), flush=True)
        except Exception as ex:
            print("%s  isnowcheckin 异常 %s" % (ts(), ex), flush=True)

    time.sleep(1.4)
print("观察结束", flush=True)
