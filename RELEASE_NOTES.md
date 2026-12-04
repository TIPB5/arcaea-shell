# Arcaea Shell — Release Notes (7.3.1c private-server client)

## Final build: `ArcaeaShell.apk` (P1 + P3 + P3d + P5a + P5b + P3e + CSB)

### 补丁清单
| # | 名称 | 位置 | 作用 |
|---|---|---|---|
| P1 | 校验去除 | `0x847a28` | songlist/packlist/unlocks 可自由修改，不再闪退 |
| P3 | host 等长改写 + 尾部立即数修正 | `0x59f1d1` / `0x5719a0` + 3 处 MOV | 内置服务器 = arcaea-api / arc-auth.tipb5.top |
| P3d | 动态 host | 拷贝块钩 ×2 | `/sdcard/ArcaeaData/server.txt` 运行时换服（≤22 字符，重启生效） |
| P3e | 地址栏接线 | 构建钩 + 处理钩 | 登录界面 server_field → 点登入自动写 server.txt |
| P5a | 内容外置钩 | `0x1a581b0` | `/sdcard/ArcaeaData/` 覆盖 songlist/aff 等文本资源 |
| P5b | 路径外置钩 | `0x91c898` | 同目录覆盖音频/贴图等一切资源路径 |
| CSB | server_field 控件 | Login.csb | 登录界面新增 "Server Address" 输入行 |

### 服务器（arcaea-server）
- 51 端点原版协议兼容（URL 任意前缀）、用户名/邮箱/ID/用户码登录、Basic/表单/JSON 凭证
- 全曲包解锁下发（user/me = 64/64 owned）
- PTT **(best30+recent10)/40**（目标公式；`ARCAEA_PTT_MODE=modern` 切 7.0+ 公式）
- 云存档 8 组、成绩两段式 + submission_hash 反作弊 + 分数自洽校验
- 排行榜（我的窗口/榜单/好友）、曲库热更新、Web 管理后台
- Docker Compose 一键部署；公网验收 **12/12 PASS**（scripts/acceptance.py）

### 验证状态
- ✅ 解包/逆向/校验去除：真机验证
- ✅ 最终构建雷电零崩溃启动（含全部新补丁；曾修 fopen-mode SIGSEGV）
- ✅ 私服全链路：公网 12/12（含成绩→PTT 在线实证）
- ✅ CF 隧道上传下载 MD5 级验证
- ⏳ UI 三项点检（登录 / 地址栏观感 / ARCAEADATA-OK 信标）——游戏已在模拟器待命

### 已知限制
- server.txt 换服重启生效；填空=默认私服
- 动态 host ≤22 字符（SSO 约束）
- 32 位 (armeabi-v7a) 未补（设备全覆盖 arm64；调研归档于 patches.md）
