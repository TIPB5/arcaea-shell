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
| 账户（用户名密码注册登录） | 注册/登录/token 实测（HTTP 200） | ✅ |
| 成绩存档 | 51 端点全实现；score/token→score/song 两段式 + submission_hash | ✅（协议冒烟 74 项过） |
| PTT best30+recent10 | `app/ptt.py` 新公式 (Σbest30+Σrecent10)/40 基准 + 单曲三段式 | ✅ |
| 排行榜 | /rank 按 PTT 排序、分页 | ✅ |
| 曲库实时更新 | `data/baseline/*.json` + 管理后台条目合并下发，重启即生效 | ✅ |
| Web 管理 UI | `/admin/`（用户/排行榜/曲库/上传），admin 引导自举 | ✅ |
| 公网可用 | `https://arcaea.tipb5.top` + arcaea-api / arc-auth 双主机 health 200 | ✅ |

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
2. **服务器部署**（等用户一条命令）：全解锁生效
3. ⬜ P6 armeabi-v7a 32 位补丁（可选；arm64 已覆盖雷电与主流真机）
