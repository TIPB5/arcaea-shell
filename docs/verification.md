# 目标完成度核对表（evidence map）

> 对照总目标逐项列证据。状态：✅=已验证 / 🟡=已实现待真机验收 / ⬜=待办。

## ① 解包 + IDA 逆向 + 校验 patch

| 项 | 证据 | 状态 |
|---|---|---|
| 解包/重打包/签名工具链 | `scripts/extract_apk.py`→`repack.py`，产物 2.23GB 已签名 | ✅ |
| IDA 逆向 libcocos2dcpp.so | 校验链 `sub_847384`、MD5 常量、exit(0)@0x847a28 全定位 | ✅ |
| songlist/packlist 校验去除 | P1 补丁 `B 0x847864`；雷电实测改 songlist 不闪退、进程 60s+ 稳定 | ✅ |

## ② 全量壳子包

| 项 | 证据 | 状态 |
|---|---|---|
| 去校验 | P1（同上） | ✅ |
| 全部曲包解锁 | 服务器 `user/me` 全量下发已拥有；本地实测 **catalog 64 = owned 64**（`scripts/verify_packs.py`） | ✅（线上待部署生效） |
| 自制谱 /sdcard/ArcaeaData | P5a 内容钩（0x1a581b0）+ P5b 路径钩（0x91c898）；覆盖 songlist/aff/音频 | 🟡 待真机验证 |
| 登录界面服务器地址栏 | CSB 克隆 `server_field`（解码回验 ✓）+ P3e 接线（点击→写 server.txt）+ P3d 运行时覆盖 | 🟡 待真机验收 |
| 用户名密码登录 | 登录框 = 原版 Login.csb 布局 + server_field 行；服务器 Basic/表单/JSON 三格式兼容、用户名/邮箱/ID/用户码四标识符 | 🟡 待真机验收（域名尾部已修复） |
| 重签名后雷电验证 | P1 部分已验；六补丁包待装 | 🟡 |

## ③ 私服（兼容原版协议）

| 项 | 证据 | 状态 |
|---|---|---|
| 账户（用户名密码注册登录） | 公网验收 suite：register + basic-auth + 邮箱标识符登录全过 | ✅ |
| 成绩存档 | 云存档双向实测；**score/token→score/song 提交在线实测**：哈希反作弊+分数自洽过→入库→PTT 产出（rating=298=0.298×1000 算术吻合） | ✅ |
| PTT best30+recent10 | 目标公式为默认；数值实证 computed=expected（scripts/verify_ptt.py） | ✅ |
| 排行榜 | /score/song/me（我的窗口）+ /score/song（榜单）实测 200 | ✅ |
| 曲库实时更新 | 公网 songlist 570 首 + bundle 64 包 + baseline/后台合并机制 | ✅ |
| Web 管理 UI | /admin/ 实测 200 | ✅ |
| 公网可用 | `scripts/acceptance.py` 公网全链路 **12/12 PASS** | ✅ |

## ④ 宝塔 Docker + CF 隧道

| 项 | 证据 | 状态 |
|---|---|---|
| Docker Compose 部署 | `arcaea-server` 容器 Up（127.0.0.1:8090→8080），git pull 即更新 | ✅ |
| CF 隧道 | withu 隧道 8 路由（含 arcaea-api / arc-auth） | ✅ |
| 上传下载测试 | 3.6MB ogg 上传→清单→一次性 token 下载→**MD5 逐一核对一致**→token 防重放 403 | ✅ |

## ⑤ GitHub 双仓库

| 项 | 证据 | 状态 |
|---|---|---|
| arcaea-server | https://github.com/TIPB5/arcaea-server（部署文档+冒烟脚本+全解锁） | ✅ |
| arcaea-shell | https://github.com/TIPB5/arcaea-shell（补丁器 v5+CSB 工具链+协议文档+踩坑录） | ✅ |

## 剩余项

1. **真机验收**（等用户操作）：六补丁包登录联测 + ArcaeaData 实测 + server_field 行视觉确认
   - ✅ 已完成（2026-12-04 只读 adb 验证）：最终构建（P1+P3+P3d+P5a+P5b+P3e+CSB）部署雷电并
     **零崩溃启动至标题画面**（期间 P3d/P5b 通过路径大量执行无异常）；server.txt（arcaea.tipb5.top）
     与 ArcaeaData 信标 songlist 已就位 `/sdcard/ArcaeaData/`。
   - ⏳ 待点检（需 UI 输入，用户操作）：① 登录三字段（u1test1234 / arcaea.tipb5.top / test1234）
     ② Server Address 行观感 ③ 曲库第一首显示 ARCAEADATA-OK。
   - 期间修复：fopen(mode) 传字符而非指针的 SIGSEGV（详见 patches.md 踩坑录 5b）。
2. **服务器部署**：已由用户执行（公网验收 12/12 中全解锁/新登录逻辑已生效）。
3. ⬜ P6 armeabi-v7a 32 位补丁（可选；arm64 已覆盖雷电与主流真机）
