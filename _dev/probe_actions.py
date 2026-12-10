# -*- coding: utf-8 -*-
"""逐个 action 试：学生身份还能不能拿到"码/图/活动信息"。

只读探测，不发起。每条都打印服务端原话，便于判断是"没权限"还是"没活动"。
"""
import sys, os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DUIFENE_LOG_DIR",
                      os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs"))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import duifene_v3 as d

d.Auth.load()
uid = d.CI.uid()
REF = d.HOST + "/_CheckIn/PC/StudentNoCheckCount.aspx"

CASES = [("实习(学生)", "296779", "501666"), ("测试(教师)", "298803", "505019")]

CALLS = [
    ("CheckIn.ashx", {"action": "isnowcheckin"}),
    ("CheckIn.ashx", {"action": "getcodeimage"}),
    ("CheckIn.ashx", {"action": "getcheckincode"}),
    ("CheckIn.ashx", {"action": "getcode"}),
    ("CheckIn.ashx", {"action": "getcheckinfo"}),
    ("CheckIn.ashx", {"action": "getcheckininfo"}),
    ("CheckIn.ashx", {"action": "getstudentcheckin"}),
    ("CheckIn.ashx", {"action": "getcheckinstate"}),
    ("MBCount.ashx", {"action": "gettclasscheckinlistbypage", "pageindex": "0", "pagesize": "20", "key": ""}),
    ("MBCount.ashx", {"action": "gettclasscheckinlistbypage", "pageindex": "0", "pagesize": "20",
                      "key": "", "t": "cking"}),
    ("MBCount.ashx", {"action": "getcheckintotalbyciid", "t": "cking"}),
    ("MBCount.ashx", {"action": "getcheckinlistbyday"}),
    ("CheckInRoomHandler.ashx", {"action": "getroom"}),
]

for name, cid, clid in CASES:
    print("=" * 30, name, "cid", cid, "clid", clid)
    for path, extra in CALLS:
        data = dict(extra)
        data["cid"] = cid
        data["courseid"] = cid
        data["classid"] = clid
        data["studentid"] = uid
        data["ciid"] = "0"
        try:
            r = d.session.post(d.HOST + "/_CheckIn/" + path, data=data, timeout=12,
                               allow_redirects=False,
                               headers={**d.FORM_H, "X-Requested-With": "XMLHttpRequest",
                                        "Referer": REF})
            body = (r.text or "").replace("\n", " ")
            head = body[:150]
            flag = ""
            for kw in ("msg\":-1", "登录", "无权", "教师", "不存在", "base64", "data:image"):
                if kw in body[:400]:
                    flag += (" [%s]" % kw)
            print("  %-24s %-26s %s len=%-6d%s %s" % (
                path, extra.get("action"), r.status_code, len(body), flag, head[:96]))
        except Exception as ex:
            print("  %-24s %-26s 异常 %s" % (path, extra.get("action"), type(ex).__name__))
