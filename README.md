# Arcaea Shell（壳子客户端工程）

Arcaea 7.3.1c 私服客户端改造工程：解包 → 逆向 → 补丁 → 重打包 → 重签名一条龙。
配套服务器：[arcaea-server](https://github.com/TIPB5/arcaea-server)。

> 公开仓库只含脚本与文档，**不含任何游戏资源**（APK / 歌曲 / 谱面 / 图片）。
> 使用者需自备正版 `arcaea_7.3.1c.apk` 放到本目录后运行流水线。

## 目录结构

```
arcaea-shell/
├── README.md            ← 本文件
├── docs/
│   ├── patches.md       ← 补丁清单与技术细节（含地址、字节、原理）
│   └── arcaea_api_protocol.md  ← 客户端 API 协议规格（字段级）
└── scripts/             ← 全流程脚本（python 3.10+）
    ├── extract_apk.py   ← 解包
    ├── patch_so.py      ← 原生补丁（校验去除等）
    ├── repack.py        ← 替换 + APKEditor 重建 + zipalign + apksigner 签名
    └── deploy_test.py   ← adb 推送安装 + 启动 + 崩溃检查
```

## 工具依赖

| 工具 | 用途 | 获取 |
|---|---|---|
| Python 3.10+ | 流水线 | - |
| JDK 17（含 keytool） | 签名 | 系统安装 |
| APKEditor.jar | manifest 编辑 / APK 重建 | github.com/REAndroid/APKEditor |
| zipalign / apksigner | 对齐 / 签名 | Android build-tools（build-tools_r34-windows.zip 内 `android-14/`） |
| capstone (pip) | 交叉引用扫描 | `pip install capstone` |

## 流水线用法

```powershell
python scripts/extract_apk.py            # 1. 解包 arcaea_7.3.1c.apk -> apk_extracted/
#    （改 manifest：加 MANAGE_EXTERNAL_STORAGE / WRITE_EXTERNAL_STORAGE，APKEditor 解码树改完重建）
python scripts/patch_so.py               # 2. 对 libcocos2dcpp.so 应用补丁表
python scripts/repack.py                 # 3. 替换进解码树 -> 重建 -> zipalign -> 签名 -> ArcaeaShell.apk
python scripts/deploy_test.py            # 4. 装进雷电模拟器并验证
```

## 已完成的补丁（v1）

| # | 目标 | 地址 (arm64) | 补丁 | 状态 |
|---|---|---|---|---|
| P1 | songlist/packlist/unlocks 完整性校验 → `exit(0)`（闪退根因） | `0x847a28` | `bl exit` → `B 0x847864`（跳正常收尾；不能 NOP，相邻冷路径是 `__stack_chk_fail`） | ✅ 真机验证 |
| P2 | manifest 存储权限（ArcaeaData 读写） | AndroidManifest.xml | + `MANAGE_EXTERNAL_STORAGE` + `READ/WRITE_EXTERNAL_STORAGE(maxSdk 32)` + `requestLegacyExternalStorage` | ✅ 验证 |

## 待完成的补丁（v2，见 docs/patches.md）

| # | 目标 | 方案 |
|---|---|---|
| P3 | 服务器地址运行时可配（UI 行 + URL 覆盖） | 钩 `sub_1751960`（base+endpoint 拼接器，全请求咽喉）：读 `/sdcard/ArcaeaData/server.txt` 覆盖含 `lowiro.com` 的 base；CSB 克隆 username_field 为 server_field + 小段原生代码持久化 |
| P4 | TLS 证书固定绕过 | pin 表按 host 键控（arcapi-v4/auth-v2 各 8 个 SPKI pin）；自定义 host 无 pin 条目时预期直接放行——需实测；不行则钩 pin 校验函数 |
| P5 | ArcaeaData 资源重定向 | FileUtils 搜索路径前插 `/storage/emulated/0/ArcaeaData/`，songlist/packlist/unlocks/歌曲 全部可外置覆盖 |
| P6 | armeabi-v7a 同款校验补丁 | 32 位机型兼容（arm64 已覆盖主流） |

## 逆向要点（详见 docs/patches.md）

- 引擎：Cocos2d-x，主逻辑 `lib/arm64-v8a/libcocos2dcpp.so`（29MB，符号大部分保留 RTTI）
- 包名 `moe.low.arc`，入口 `low.moe.AppActivity`
- API 主机：`arcapi-v4.lowiro.com`（游戏）/ `auth-v2.lowiro.com`（登录），TLS pinning 各 8 个 SPKI
- 校验机制：加载 `songs/songlist|packlist|unlocks` → 哈希 → 与内置常量对比 → 失败 `exit(0)`
- 登录 UI：`assets/layouts/mainmenu/network/Login.csb`（username_field / password_field / confirm_button / forgot_button）
- 全曲包解锁：服务器端下发即可（purchase/save 接口），无需客户端补丁

## 重签名与安装

流水线用 `tools/arc.jks`（自生成 keystore）签名。安装到设备需卸载官方版（签名不同）。
模拟器（雷电 9 / Android 9）已验证：改包启动稳定、修改 songlist 不再闪退。
