# -*- coding: utf-8 -*-
"""探测：学生身份（实习 296779 / TClassID 501666）还能访问哪些与签到码相关的入口。

只读，不发起、不签到。老师身份（测试 298803）作为对照。
"""
import sys, os, re

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DUIFENE_LOG_DIR",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import duifene_v3 as d

d.Auth.load()
REF_PC = d.HOST + "/_CheckIn/PC/TeachCheckInList.aspx"
REF_STU = d.HOST + "/_CheckIn/PC/StudentNoCheckCount.aspx"

TARGETS = [("实习(学生)", "296779", "501666"), ("测试(教师)", "298803", "505019")]

GETS = [
    "/_CheckIn/PC/TeachCheckIn.aspx?courseid=%s&moduleid=7&classtype=1",
    "/_CheckIn/PC/TeachCheckInList.aspx",
    "/_CheckIn/MB/TeachCheckInList.aspx",
    "/_CheckIn/PC/StudentNoCheckCount.aspx",
    "/_CheckIn/MB/StudentNoCheckCount.aspx",
    "/_CheckIn/PC/StudentCheckIn.aspx",
    "/_CheckIn/MB/StudentCheckIn.aspx",
    "/_CheckIn/MB/TeachCheckIn.aspx?classid=%s&temps=30&checktype=1&isrefresh=0&timeinterval=0&roomid=0&match=0.9",
    "/_CheckIn/PC/CheckIn.aspx",
    "/_CheckIn/CheckIn.aspx?courseid=%s",
]

POSTS = [
    ("/_CheckIn/MBCount.ashx", "action=gettclasscheckinlistbypage&classid=%s&pageindex=0&pagesize=20&key="),
    ("/_CheckIn/MBCount.ashx", "action=getcheckintotalbyciid&ciid=0&t=cking"),
    ("/_CheckIn/MBCount.ashx", "action=getstudentinlogbyday&classid=%s&studentid=%s"),
    ("/_CheckIn/CheckIn.ashx", "action=getcheckinfo&cid=%s"),
    ("/_CheckIn/CheckIn.ashx", "action=isnowcheckin&cid=%s"),
    ("/_CheckIn/CheckIn.ashx", "action=getcode&cid=%s"),
    ("/_CheckIn/CheckIn.ashx", "action=getcheckincode&cid=%s"),
]

KEYS = ("CheckInCode", "CheckCodeKey", "checkincode", "数字码", "签到码", "HFChecktype")


def scan(t):
    hits = [k for k in KEYS if k in t]
    title = (re.search(r"<title>(.*?)</title>", t, re.S) or [None, ""])[1].strip()
    return title[:22], hits


for name, cid, clid in TARGETS:
    print("=" * 26, name, "courseid", cid)
    for u in GETS:
        url = u % cid if "%" in u else u
        try:
            r = d.session.get(d.HOST + url, timeout=12, allow_redirects=False,
                              headers={"Referer": REF_PC})
            t = r.text or ""
            ti, hits = scan(t) if r.status_code == 200 else ("", [])
            print("  GET %-72s %s len=%-6d %s %s" % (
                url[:72], r.status_code, len(t), ti,
                ("→" + (r.headers.get("Location") or "")[:34]) if r.headers.get("Location") else hits))
        except Exception as ex:
            print("  GET %-72s 异常 %s" % (url[:72], type(ex).__name__))
    for path, data in POSTS:
        body = data % (clid if "%s" in data and "classid" in data else cid)
        if body.count("%s"):
            body = body % d.CI.uid()
        try:
            r = d.session.post(d.HOST + path, data=body, timeout=12, allow_redirects=False,
                               headers={**d.FORM_H, "X-Requested-With": "XMLHttpRequest",
                                        "Referer": REF_STU})
            t = (r.text or "")[:200].replace("\n", " ")
            print("  POST %-28s %-58s %s %s" % (path.split("/")[-1], body[:58], r.status_code, t[:110]))
        except Exception as ex:
            print("  POST %-28s 异常 %s" % (path.split("/")[-1], type(ex).__name__))
