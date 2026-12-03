# Arcaea Shell（壳子客户端工程）

Arcaea 7.3.1c 私服客户端改造工程：解包 → 逆向 → 补丁 → 重打包 → 重签名一条龙。
配套服务器：[arcaea-server](https://github.com/TIPB5/arcaea-server)。

> 公开仓库只含脚本与文档，**不含任何游戏资源**。使用者需自备正版
> `arcaea_7.3.1c.apk` 放到本目录后运行流水线。

## 当前补丁状态（v5 补丁器）

| # | 补丁 | 地址 | 状态 |
|---|---|---|---|
| P1 | songlist/packlist/unlocks 校验去除（改数据不再闪退） | `0x847a28` `bl exit`→`B 收尾` | ✅ 真机验证 |
| P3 | 服务器 host 改写（等长）：`arcaea-api.tipb5.top` / `arc-auth.tipb5.top` | `0x59f1d1` / `0x5719a0` | ✅ 隧道 health 200 |
| P5a | 文件内容加载钩（ArcaeaData 内容外置：songlist/aff 等） | `0x1a581b0` | ✅ 已出包待测 |
| P5b | 路径解析钩（ArcaeaData 路径外置：音频/贴图全覆盖） | `0x91c898` | ✅ 已出包待测 |

代码洞使用 `0x4b3c68` 处的 compiler-credits 死字符串区（ELF 零改动）。
详细原理与踩坑记录：`docs/patches.md`。

## 使用说明

### 构建
```powershell
python scripts/patch_so.py     # 应用 P1+P3+P5a+P5b 到 libcocos2dcpp.so
python scripts/repack.py       # 替换进 APKEditor 解码树 → zipalign → apksigner → ArcaeaShell.apk
```

### 安装（需卸载官方版，签名不同）
```
adb uninstall moe.low.arc
adb install ArcaeaShell.apk
```

### 连接私服
客户端内置服务器为本私服（`arcaea-api` / `arc-auth`.tipb5.top）。
游戏内：主菜单 →「网络」→「登入」→ 用户名密码登录（管理后台可开户）。
**登录界面的服务器地址栏（运行时可配）在开发中**；当前换服务器需改二进制常量后重新打包
（`scripts/patch_so.py` 顶部 `HOST_GAME` / `HOST_AUTH`，注意**等长约束**：20/18 字符，
或后续版本的 server.txt 动态覆盖）。

### 自制谱 / 曲库外置（ArcaeaData）
```
/sdcard/ArcaeaData/songs/songlist            # 曲目列表（覆盖包内同名）
/sdcard/ArcaeaData/songs/packlist            # 曲包列表
/sdcard/ArcaeaData/songs/unlocks             # 解锁
/sdcard/ArcaeaData/songs/<曲目id>/*.aff      # 谱面
/sdcard/ArcaeaData/songs/<曲目id>/base.ogg   # 音频
```
文件存在即优先于 APK 内置；不存在则原样读内置（P5a+P5b 双钩实现）。

**一键验收**：`python scripts/make_arcaeadata_test.py` 生成 `test_arcaeadata/`，
`adb push test_arcaeadata /sdcard/ArcaeaData/` 后启动游戏——曲库里第一首标题变成
`ARCAEADATA-OK` 即外置生效；删掉该文件即还原。

## 工具依赖

Python 3.10+（capstone、keystone-engine）、JDK 17、APKEditor.jar、
Android build-tools（zipalign/apksigner）。`tools/arc.jks` 为自生成签名（CN=Arcaea Shell）。

## 目录

```
scripts/patch_so.py     补丁器 v5（P1+P3+P5a+P5b，含全部断言）
scripts/repack.py       重建/对齐/签名流水线
scripts/extract_apk.py  解包
scripts/deploy_test.py  adb 推装 + 启动 + 崩溃检查
docs/patches.md         补丁原理 + 逆向笔记 + 踩坑记录
docs/arcaea_api_protocol.md  字段级 API 协议规格
```
