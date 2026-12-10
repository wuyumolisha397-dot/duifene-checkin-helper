# -*- coding: utf-8 -*-
"""快通路测试：isnowcheckin 当触发器 → 大屏取码 → 直接提交。

实测背景（2026-12-10）：老师 12:51:07 发起、12:51:37 截止，isnowcheckin 12:51:12
就报「存在签到！」，而 getstudentinlogbyday 到 12:51:36 才列出记录。
"""
import sys, os, io, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["DUIFENE_LOG_DIR"] = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_testlogs")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import duifene_v3 as d

LOGS = []
for lvl in ("i", "w", "e", "d"):
    setattr(d.log, lvl, lambda m, *a, _l=lvl: LOGS.append((_l, m)))

STATE = {"now": True, "board": {"type": "1", "ciid": "2596418", "key": "7135"},
         "code": (True, "签到成功！"), "posts": []}

d.CI.uid = classmethod(lambda cls, *a, **k: "7541232")
d.CI.now = classmethod(lambda cls, cid: STATE["now"])
d.CI.board = classmethod(lambda cls, cid, want="": STATE["board"] or None)
d.CI.student_page = classmethod(lambda cls: False)
d.CI.mark_done = classmethod(lambda cls, rid: cls.done.add(str(rid)))
d.CI.code = classmethod(lambda cls, uid, code: (STATE["posts"].append(code), STATE["code"])[1])


def mk():
    s = d.Loop()
    s._cid = "298803"; s.cn = "测试"
    return s


# ── 1) 活动进行中 → 直接按大屏的码签，且一条活动只签一次 ──
s = mk()
d.CI.done.clear(); STATE["posts"].clear()
s._fast()
assert STATE["posts"] == ["7135"], STATE["posts"]
assert "2596418" in d.CI.done, d.CI.done
n = len(STATE["posts"])
s._fast()
assert len(STATE["posts"]) == n, "成功后又签了一次：%s" % STATE["posts"]
print("1) 快通路按大屏码签成功、且不重复 OK")

# ── 2) 没有进行中的签到 → 一个请求都不该花在取码上 ──
s2 = mk(); STATE["now"] = False; STATE["posts"].clear()
s2._fast()
assert STATE["posts"] == [], STATE["posts"]
STATE["now"] = True
print("2) 没活动时静默 OK")

# ── 3) 大屏还没同步出 type（后端有、页面 0）→ 不乱签，也不烧重试 ──
s3 = mk(); STATE["board"] = {"type": "0", "ciid": "", "key": ""}
before = dict(s3._tried)
s3._fast()
assert s3._tried == before, s3._tried
STATE["board"] = {"type": "1", "ciid": "2596418", "key": "7135"}
print("3) 大屏 type=0 时不乱签 OK")

# ── 4) 学生版页面：取不到码 → 冷却 60 秒，别每秒都问 ──
s4 = mk(); STATE["board"] = None
d.CI.student_page = classmethod(lambda cls: True)
s4._fast()
assert s4._fast_until > time.time() + 30, s4._fast_until
STATE["board"] = {"type": "1", "ciid": "2596418", "key": "7135"}
d.CI.student_page = classmethod(lambda cls: False)
print("4) 学生页 → 冷却 60 秒 OK")

# ── 5) 汉字签到也走快通路，且码被 percent-encode ──
s5 = mk(); d.CI.done.clear(); STATE["posts"].clear()
STATE["board"] = {"type": "4", "ciid": "2596420", "key": "觞瑄鄞茕"}
submits = []
d.CI.code = classmethod(lambda cls, uid, code: (submits.append(code), (True, "签到成功！"))[1])
s5._fast()
assert submits and submits[0] == "觞瑄鄞茕", submits
print("5) 汉字活动也走快通路 OK")

# ── 6) 失败要按重试节奏，别每 2 秒猛敲 ──
s6 = mk(); d.CI.done.clear()
STATE["board"] = {"type": "1", "ciid": "2596421", "key": "1111"}
d.CI.code = classmethod(lambda cls, uid, code: (False, "签到码错误"))
s6._fast()
st = s6._tried["2596421"]
assert st["next"] > time.time(), st
cnt = st["count"]
s6._fast()
assert s6._tried["2596421"]["count"] == cnt, "没等冷却期就又试了一次：%s" % s6._tried["2596421"]
print("6) 失败遵守重试冷却 OK")

# ── 7) 学生身份读不到大屏时，手动码要能当场签（不等 30 秒的记录） ──
s7 = mk(); d.CI.done.clear(); submits.clear()
STATE["board"] = None                                 # 大屏 302 / 学生版
d.CI.student_page = classmethod(lambda cls: True)
d.MANUAL["code"] = "8899"
d.CI.code = classmethod(lambda cls, uid, code: (submits.append(code), (True, "签到成功！"))[1])
s7._fast()
assert submits == ["8899"], submits
n = len(submits)
s7._man_next = 0
s7._fast()
assert len(submits) == n, "同一个手动码签成了还在重复提交"
print("7) 学生身份 + 手动码当场签、不重复 OK")

# ── 8) 手动码错了：连试 3 次就停手，别一直敲 ──
s8 = mk(); submits.clear(); s8._fast_until = 0
d.CI.code = classmethod(lambda cls, uid, code: (submits.append(code), (False, "签到码错误"))[1])
d.MANUAL["code"] = "0000"
for _ in range(6):
    s8._man_next = 0
    s8._fast()
assert len(submits) == 3, "错了还继续敲：%s 次" % len(submits)
print("8) 错码连试 3 次停手 OK")

# ── 9) 没有进行中的签到：手动码也不该提交 ──
s9 = mk(); submits.clear(); STATE["now"] = False
d.MANUAL["code"] = "1234"
s9._fast()
assert submits == [], submits
STATE["now"] = True
d.MANUAL["code"] = ""
print("9) 没活动时不提交手动码 OK")

print("ALL OK")
