# 补丁技术细节与逆向笔记（Arcaea 7.3.1c / libcocos2dcpp.so arm64）

基址 0x0。arm64 so 图像 vaddr == file offset（第一段 LOAD）。

## P1 校验去除（✅ 完成）

**现象**：修改 `assets/songs/songlist` / `packlist` / `unlocks` 后启动闪退。

**机制**（`sub_847384`，0x847384，0x9cc 字节）：
1. 依次经文件管理器单例（`sub_11F9064`，全局 `qword_1C78258`，vfunc+40 = 读文件字符串）加载
   `songs/songlist`、`songs/packlist`、`songs/unlocks`；
2. 对内容做哈希（`sub_124B018` / `sub_10E06F4` 链），与内置常量对比：
   - 期望值 1：`off_1C6B678` → `0x564545` = `c47795fd7330384a04c759e557f21f47`
   - 期望值 2：`off_1C32518` → `0x5882bd` = `9e79cb484a522d4b1ad15799ea208de0`
   - （32 位十六进制 = MD5 形态，但不是文件原始 MD5，是加盐哈希）
3. 任一不符 → `exit(0)`（0x847a28）——静默退出 = 闪退。

**补丁**：`0x847a28` 原字节 `B6 B2 4A 94`（`bl exit`）→ `8F FF FF 17`（`B 0x847864`）。
⚠️ **不能 NOP**：exit 调用后紧邻 `bl __stack_chk_fail`（0x847a2c）冷路径，NOP 会跌进去触发
"stack corruption detected" abort（实测踩过）。

**同族校验**（本地存档，抛 `FileUtilsSaveError` 异常，未 patch）：
- `sub_C6C680` LoadMissionStates（`*ms` 文件）失败 → throw，日志 `LoadMissionStates failed hash check. HashKey:`
- `sub_1485C78` LoadUnlocksMap（`*un` 文件）失败 → throw，日志 `LoadUnlocksMap failed hash check. HashKey:`

## P2 manifest 存储权限（✅ 完成）

APKEditor 解码 AndroidManifest.xml 后加：
```xml
<uses-permission android:name="android.permission.MANAGE_EXTERNAL_STORAGE" />
<uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />
<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE" android:maxSdkVersion="32" />
<!-- <application> 上加 -->
android:requestLegacyExternalStorage="true"
```

## P3 服务器地址运行时覆盖（待做）

**请求咽喉**：`sub_1751960`（0x1751960，~0xC0 字节）= `concat(base_string, endpoint_cstr)`，
全客户端端点拼接都过它（如调用点 0xa3af8c 传入 "auth/login"）。

**方案**：
1. 新建代码洞（借用死函数，如 `StartScene::showTesterLoginOrTooEarly` 本体），
   逻辑：读 `/sdcard/ArcaeaData/server.txt`（一次）得 override（如 `https://arcaea.tipb5.top`），
   非空则在 `sub_1751960` 入口把 x0（base）替换为 override 的 std::string*；
2. 用 keystone 汇编注入，入口 8 字节 `B cave` 跳板，洞尾跳回 0x1751964；
3. UI：克隆 Login.csb 的 username_field 节点为 server_field（flatbuffer 重写），
   或运行时在 `sub_AE6F34`（登录框构建，0xae6f34）尾部注入创建 TextField；
   确认按钮回调里读 server_field 文本写入 server.txt。
   已知控件访问模式：`vfunc+528(getChildByName)`、`sub_1827A68`(占位文本)、`sub_113DC94`(设文本)。

**备用简化**：无 UI 前可先把 override 默认值硬编到洞里（固定指向自己的服务器），
UI 行后续补——先跑通连通性。

## P4 TLS pinning（待做，预期低成本）

全局构造（0x89e9xx 区）为两个 host 建 pin 表：
- `arcapi-v4.lowiro.com`（SSO 常量 0x59f1d0，首字节 0x28 为长度编码）
- `auth-v2.lowiro.com`（SSO 常量 0x57199f）
各 8 个 base64 SPKI SHA-256 pin（如 `C5+lpZ7tcVwmwQIMcRtPbsQtWLABXhQzejna0wHFr8M=`）。
pin 表按 host 键控（map at `xmmword_1C708E0` 等）→ **自定义 host 应无 pin 条目，
大概率直接跳过校验**。若实测仍拒绝，回退方案：找 pin 比较函数 NOP。

## P5 ArcaeaData 重定向（待做）

目标：`/storage/emulated/0/ArcaeaData/`（Android 9 上即 /sdcard/ArcaeaData）作为
**最高优先搜索路径**：songs/songlist、packlist、unlocks、歌曲资源均可外置覆盖
（配合 P1 即"实时更新曲库"的客户端侧实现）。
方案：cocos `FileUtils` 搜索路径向量前插（找 `FileUtilsAndroid` 初始化/`setSearchPaths`，
参考字符串 `getCocos2dxWritablePath` 0x5794f4 的 xref 链），或钩 `fullPathForFilename`。

## 其他逆向笔记

- **错误码分发表** `sub_ED1E64`（0xed1e64）：服务器 error_code → 文案。
  case 120 = "WARNING! You are using a modified version of Arcaea."（服务器反作弊下发，
  客户端上传 `*_checksum=` 系列字段：clearlamps/scores/clearedsongs/story/unlocklist/
  version/installid/devicemodelname/finalestate）。
- **API 协议**：见 docs/arcaea_api_protocol.md（51 端点字段级、submission_hash、
  新 PTT 公式、云存档 8 组结构、下载清单、URL 混淆前缀）。
- **登录流程**：`MainMenuScene::showUserLogin`（0xae6f34 加载 Login.csb）→
  `OnlineManager::login(user, pwd, DownloadFileRequirement)` → `auth/login`（Basic 认证）。
- **字符串引用技巧**：SSO 短串以长度字节内联（"(" = 0x28 = len20*2），
  代码用 `ldr q` 拷贝，交叉引用要按 `adrp+add` 后跟 `ldr q` 识别。
- **工具链**：APKEditor（manifest/重建，产物 zipalign 兼容）→ zipalign -p 4 → apksigner；
  python zipfile 直接重打包 zipalign 不认（数据描述符问题），勿用。
