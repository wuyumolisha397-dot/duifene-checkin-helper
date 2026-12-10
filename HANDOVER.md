# 对分易签到助手 · 交接文档

> 交接对象：反重力
> 最后更新：2026-12-10 18:30
> 当前版本：**v3.25**（产物 `dist/对分易签到助手_v3.25.exe`，提交 `9980f92`）

---

## 1. 一句话说明

一个 Windows 单文件小工具（Python + tkinter），代学生/教师完成对分易（www.duifene.com）的课堂签到。支持四类签到：**定位、数字码、二维码、汉字**，其中数字码/汉字/二维码依赖「教师端大屏页」取码。

代码只有一个主文件 `duifene_v3.py`（约 2600 行），PyInstaller onefile 打包成 22MB 的 exe，无需安装 Python。

---

## 2. 交接前必须知道的第一件事（2026-12-10 平台改版）

**平台把取码权限从「账号级」收紧成了「按课程判」。**

| 时间 | 行为 |
|---|---|
| 2026-10-29 ~ 11-04 | 账号只要有教师身份，读**任何**课的 `TeachCheckIn.aspx` 都返回教师版页面（含取码域） |
| 2026-12-10 起 | 只有**这门课的任课教师**才拿得到；其余账号一律 `302 → /_UserCenter/PC/index.aspx` |

实证（同一时刻）：

```
本机账号（老师）：测试 298803（我教）→ HTTP 200，6 个 HF 取码域齐全
                 实习 296779（我是学生）→ HTTP 302
                 高等数学B1（我是学生）→ HTTP 302
另一账号 uid 7573541：18:17 是「陈子豪 同学」→ 302
                     18:20 已切成「陈子豪 老师」→ 仍然 302
```

**影响**：在以学生身份加入的课里，数字码 / 汉字 / 二维码 **无法自动取码**，手工填码（左栏『手动码』）是唯一来得及的方式。定位签到不受影响。

**这是服务端判定，客户端绕不过去**。任何"想办法读到页面"的尝试都只会拿到 302，别在这上面耗时间。

---

## 3. 四类签到的实现

| 类型 | `CheckInType` | 码从哪来 | 提交接口 | 现状 |
|---|---|---|---|---|
| 定位 | 3 | 不需要码；用教室/活动坐标提交 | `CheckInRoomHandler.ashx` | 可用（学生也可用） |
| 数字码 | 1 | 大屏页 `HFCheckCodeKey` | `CheckIn.ashx?action=studentcheckin` | 仅任课教师可自动；否则手填 |
| 汉字 | 4 | 大屏页 `HFCheckCodeKey`（已是正确顺序的 4 字） | 同上（需 percent-encode） | 同上 |
| 二维码 | 2 | 大屏页 `HFCheckCodeKey`（base64 JPG）→ 本地 zxing 解码 | `QrCodeCheckOK.aspx?state=` | 同上 |

### 3.1 定位（唯一在学生身份下仍能全自动的）

- 圆心是黑盒：服务端不下发，学生端页面里 `$('#latitude').val()` 全被注释掉。
- 候选顺序（`loc_candidates()`）：活动自带坐标 → 签到页坐标 → 人工校准 → **教室表（优先 HFRoomID 那间）** → 上次成功点 → 兜底。
- 换候选靠 `s._tried[rid]["count"]` 推下标。**历史 bug**：曾把"第几个候选"存每轮重建的 dict 里，导致 9 次重试全打同一个点。
- 服务端圆心实证：提交点距「e3」教室 34.1m 时，老师端显示 36m → 圆心就是教室表那间。

### 3.2 数字码 / 汉字

- 码只在**活动进行中**的大屏页里；活动结束后没有任何补救接口。
- `studentcheckin` 只要 `studentid + checkincode`，**不需要记录 ID**（这一点很关键，见 §5）。
- 汉字必须 `quote(code, safe="")`：requests 的 str body 由 http.client 按 **latin-1** 发送，中文会直接抛 `UnicodeEncodeError`。历史上汉字签到"从未成功"就是这个原因。

### 3.3 二维码

- 大屏页的 `HFCheckCodeKey` 就是二维码图片的 base64 JPG，本地 zxingcpp 解码后拿到 `e=` 令牌。
- 两条提交路径：
  1. **活动 ID 当 state 直签**：`QrCodeCheckOK.aspx?state=<活动ID>`（部分部署有效，先用它，省掉取图+解码+换图竞态）
  2. 回退：取图 → 解码 → `QrCodeCheckOK.aspx?state=<令牌>`
- 二维码每 2~3 秒刷新，令牌一次性；所以 `MAX_TRIES_QR` 放宽到 12。

---

## 4. 接口清单（全部实测过）

| 接口 | 方法/参数 | 说明 |
|---|---|---|
| `/AppCode/LoginInfo.ashx` | POST `Action=checklogin` | 登录态判断、uid |
| `/_UserCenter/CourseInfo.ashx` | POST `action=getstudentcourse` | 课程列表（`TClassID` + `CourseID`） |
| `/_CheckIn/MBCount.ashx` | POST `action=getstudentinlogbyday&classid=&studentid=` | **当日签到记录列表**，17 字段，**无 CheckInCode**，**有约 29 秒延迟** |
| `/_CheckIn/MBCount.ashx` | POST `action=gettclasscheckinlistbypage` | 班次列表，**带 CheckInCode 但只列已结束的场次**，不能当实时取码源 |
| `/_CheckIn/MBCount.ashx` | POST `action=deletecheckinandlog&ciid=` | 删除整场考勤（教师权限） |
| `/_CheckIn/CheckIn.ashx` | POST `action=isnowcheckin&cid=` | **这门课此刻有没有进行中的签到，5 秒级**（`{"msg":1}` / `{"msg":-1}`） |
| `/_CheckIn/CheckIn.ashx` | POST `action=studentcheckin&studentid=&checkincode=` | 提交数字码/汉字 |
| `/_CheckIn/CheckIn.ashx` | POST `action=getcodeimage&cid=` | 刷新二维码（会让上一张作废，别乱调） |
| `/_CheckIn/PC/TeachCheckIn.aspx` | POST `courseid=&moduleid=7&classtype=1` | **教师端大屏页**，隐藏域见 §4.1 |
| `/_CheckIn/MB/TeachCheckIn.aspx` | GET `classid=&temps=&checktype=1&isrefresh=0&timeinterval=0&roomid=0&match=` | **发起签到**（教师）。2026-12-10 实测：一律 302 回 `TeachCheckInAdd.aspx`，MB 页面 500，暂时不可用 |
| `/_CheckIn/QrCodeCheckOK.aspx` | GET `state=` | 二维码落地页，看文案判成败 |
| `/_CheckIn/G.aspx` | GET `e=` | 会 302（微信 oauth 域），SM 端禁用 |
| `/_CheckIn/CheckInRoomHandler.ashx` | POST `action=signin/getroom` | 定位提交 / 房间坐标 |
| `wss://wsdf.duifene.com/messageHub` | SignalR | 广播"同学签到坐标"，用于定位跟随 |

### 4.1 大屏页隐藏域

```
HFChecktype       1 数字码 / 2 二维码 / 3 定位 / 4 汉字 / 0 无活动
HFCheckCodeKey    type1→数字码  type2→二维码 base64  type4→4 个汉字（顺序已对）
HFCheckCodePinyin type4→逐字拼音
HFCheckInID       当前活动 ID
HFRoomID          活动绑定教室（定位用）
HFIsRefresh / HFTimeInterval / HFSeconds / HFTUserID / HFTClassID
HFUserRole        只有学生版页面才有：{"TUserRole":[{"ID":2,"RoleName":"学生"}]}
```

> `moduleid` 不参与判断（6/7/5 返回页面字节数完全相同）；`classtype=1` 才正确（=2 会连课程名都丢）。

---

## 5. 时序：为什么必须有「快通路」

2026-12-10 12:51:07 实测（30 秒窗口的签到）：

```
12:51:07  老师发起（窗口到 12:51:37）
12:51:12  isnowcheckin → 「存在签到！」        +5 秒
12:51:36  getstudentinlogbyday 才列出这条     +29 秒   ← 只剩 1 秒
活动期间  大屏页一直正常：type=1 / ciid / 码 / HFSeconds 倒数
```

**结论**：记录列表是"事后数据"，靠它做实时判断必然错过 30 秒的签到。所以 `_poll()` 每轮先走 `_fast()`：

```
_fast()：
  isnowcheckin 说「有」 → ① 有手动码就先用手动码当场提交
                         ② 否则读大屏页（8 秒缓存）→ 拿 type/ciid/code → 直接 _exec
```

验证（12:59 实测）：`12:59:54 发起 → 12:59:57 签到成功`，3 秒；学生记录 `StatusName=出勤`。

---

## 6. 代码地图（`duifene_v3.py`）

| 模块 | 职责 | 关键点 |
|---|---|---|
| `Log` | 日志 | 落盘 `%LOCALAPPDATA%\duifene\logs\app_YYYYMMDD.log`；WS 线程只落盘不碰控件 |
| `Limiter` | 限流静默 | 命中「频繁」→ 静默 300 秒 |
| `Auth` | 登录/Cookie | `Auth.load()` 读本地 Cookie；uid 过期返回 0 |
| `Course` | 课程列表 | `Course.list()` → (courses, uid) |
| `CI` | 签到核心 | `fetch`/`now`/`board`/`_noperm_why`/`code`/`qr_fast`/`qr_state`/`pend`/`board_why` |
| `LocMgr` / `loc_candidates` | 定位 | 候选点排序 + 成功点回写 |
| `Peer` / `Hub` | WS | 收同学广播的坐标 |
| `Loop` | 轮询主循环 | `_poll` → `_fast` → `fetch` → `pend` → `_dispatch` → `_exec` → `_do` |
| `App` | tkinter 界面 | 课程卡、开始/停止、左栏手动码、坐标管理 |
| `Manual` | 手动课程 | 持久化（`%LOCALAPPDATA%\duifene\`） |

### 关键常量

```python
POLL_BASE_MS        = 2000   # 轮询间隔
MAX_AGE_MIN         = 30     # 超过 30 分钟的活动视为旧活动
BOARD_SYNC_GRACE_S  = 120    # 大屏 type=0 且发起不满 120 秒 → 仍按「可能没同步」重试
MAX_TRIES           = 5      # 数字码/汉字
MAX_TRIES_QR        = 12     # 二维码
MAX_TRIES_LOC       = 9      # 定位
LOC_MAX_CANDS       = 5      # 最多换 5 个圆心
RETRY_GAP_S         = 2      # 失败重试间隔
COOLDOWN_S          = 300    # 限流静默
DATE_FMT            = "%Y/%m/%d %H:%M:%S"
```

---

## 7. 测试与打包

**回归测试（纯 mock，不联网，12 个全过）**

```bash
for t in test_qr test_logic test_loc test_code test_board test_closed \
         test_stale test_late test_role test_fast test_layout test_toggle; do
  .venv/Scripts/python.exe _dev/$t.py || echo "FAIL $t"
done
```

测试日志统一写到 `_dev/_testlogs/`（由环境变量 `DUIFENE_LOG_DIR` 覆盖），**不会污染真实运行日志**。

**真机自检（需要有效 Cookie）**

```bash
.venv/Scripts/python.exe _dev/selfcheck.py --course 测试     # 8 项只读自检
.venv/Scripts/python.exe _dev/selftest_live.py --course 测试 --type 1 --temps 60  # 会真发起/真签/自动删
```

**打包**

```bash
.venv/Scripts/pyinstaller.exe --clean --noconfirm duifene_v3.spec
```

打出来的 `dist/duifene_v3.exe` 再复制成 `dist/对分易签到助手_vX.YY.exe` 并同步 `归档/`。

图标：**已改回默认**（spec 无 `icon=`，代码无 `iconphoto`）。想换回自定义图标，在 `duifene_v3.spec` 的 `EXE(...)` 里加 `icon='assets/icon.ico'`，并把 `assets/icon_256.png` 加回 `datas`。

---

## 8. 踩过的坑（照着别踩）

1. **汉字签到用 str body 会炸**：http.client 按 latin-1 编码，中文抛 `UnicodeEncodeError`。必须 `quote(code, safe="")`。
2. **记录列表有 29 秒延迟**，不能用它判断"有没有新签到"。用 `isnowcheckin`。
3. **`CanApply=1` / `ApplyLimitDate` 是补签窗口**，不是签到窗口。老师结束后它照样挂着，别把它当成"活动还活着"。
4. **权限按课程**（2026-12-10 起）：读大屏页 302 时有两种原因，`_noperm_why()` 靠落地页「欢迎您，X 老师/同学」区分——学生会话可以靠"切老师+重登"解决，老师但非任课重登一百次也没用。
5. **WS 首连必 404**：`wss://wsdf.duifene.com/messageHub` 新进程第一次握手 404，隔 1 秒重试即成功（不要指数退避）。
6. **`moduleid` 是装饰**：6/7/5 返回同一份页面；`classtype=1` 才是对的。
7. **二维码令牌一次性**，2~3 秒换一张；别主动调 `getcodeimage` 把自己正在用的那张作废。
8. **发起签到的入口当前不可用**：`MB/TeachCheckIn.aspx` 302 回 `TeachCheckInAdd.aspx`，相关 MB 页面 500。这不影响取码与提交（不走那些页面）。
9. **测试脚本曾经污染真实日志**：`_dev` 下脚本必须设 `DUIFENE_LOG_DIR`，否则桩数据（"数字码 6666"）会混进 `app_*.log`，排查时会读岔。
10. **tkinter 布局**：新增控件曾把课程卡挤出视口，`_dev/test_layout.py` 锁的就是这个。

---

## 9. 交接时的待办 / 未验证

- [ ] **学生身份取码**：目前无解。唯一可能的路是让任课教师把账号加成助教/共同教师（平台是否支持未验证）。除此之外只能手填码。
- [ ] **定位签到端到端**未在"真实定位签到"里跑过（缺少真实场次）；逻辑与换圆心已用 mock 覆盖。
- [ ] **二维码链路在权限收紧后未复核**：需一门"本人任课"的课发起 type=2 才能验。
- [ ] **手动码控件**：用户明确说不需要。功能仍在（v3.25 加了"填完当场签"），若要精简可整块移除：`MANUAL`、`_set_manual`、`_sign_manual`、`_fast()` 里的手动码分支，以及 `_do()` 里"来源: 手动填写"那段。
- [ ] **平台改版监测**：`HF*` 字段名最容易变；`_dev/probe_board_all.py`、`_dev/watch2.py` 可以直接拿来探。

---

## 10. 版本演进（只列改变判断的节点）

| 版本 | 关键变化 |
|---|---|
| v3.8~v3.9 | 图标、界面整理 |
| v3.10 | 移植 WS 广播「同学签到坐标」，定位可跟随 |
| v3.11 | 修「换圆心从未生效」（`info["loc_i"]` 每轮重置） |
| v3.12 | 反算出服务端圆心=教室表那间；修 WS 首连 404 |
| v3.13 | 修汉字 latin-1 编码（此前汉字从未签成功过） |
| v3.14 | 数字码不再死认 4 位；加诊断与手动码入口 |
| v3.15 | 二维码支持"活动 ID 当 state"直签；待签到按 `CreaterDate` 取最新 |
| v3.16 | 取不到码时先判断"这场是不是早结束了"（`board_dead`） |
| v3.17 | 活动早于监听时直接说"来晚了"，不再报成取不到码 |
| v3.18/3.19 | 认出学生版/302 页面，文案改为"账号身份"而非"课程角色" |
| v3.20 | 已结束的活动只打一行日志 |
| v3.21 | 认出"302 到用户中心"，提示切老师后要重登 |
| **v3.22** | **快通路：`isnowcheckin` 当触发器，绕开 29 秒列表延迟** |
| v3.23 | 图标改回默认 |
| v3.24 | 302 的两种原因分开说（学生会话 / 不是任课教师） |
| **v3.25** | **手动码填完当场签**（8 秒防重、错码 3 次停手） |

---

## 11. 环境

- Windows 10/11，Python 3.13（`.venv`）
- 依赖：`requests`、`beautifulsoup4`、`zxingcpp`、`Pillow`、`websocket-client`、`pyinstaller`、`pefile`（校验用）
- 登录：微信 oauth 授权链接 → 回调地址粘贴回程序；Cookie 存在 `%LOCALAPPDATA%\duifene\`，**约 5~6 天过期**
- 日志/取证：`%LOCALAPPDATA%\duifene\logs\`，`dump\` 子目录存异常页面原文（`board_type0` / `board_student` / `board_noperm` / `qr_*`）

---

## 12. 一句话给接手的人

自动化的天花板不在代码，在服务端：**能不能取到码，取决于你是不是这门课的任课教师**。代码这边已经把能做的做完了——5 秒级发现、3 秒内签完、失败不空转、日志能一眼定性。剩下的只有等平台改回来，或者拿到那门课的教师权限。
