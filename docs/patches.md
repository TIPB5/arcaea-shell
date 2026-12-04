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

## P3 服务器地址覆盖（进行中，两阶段）

**阶段一（已出包）：host 常量等长改写**
- 0x59f1d1 `arcapi-v4.lowiro`(16B) → `arcaea-api.tipb5`；0x5719a0 `auth-v2.lowiro.c`(16B) → `arc-auth.tipb5.t`
- ⚠️ **关键坑（曾致客户端零流量）**：拷贝序列不是整串加载——**前 16 字节走 ldr q 读常量，
  尾部 4/2 字节是编译期烘焙的 MOV 立即数**（游戏 `mov w9,#0x632e; movk w9,#0x6d6f`=".com"，
  认证 `mov w9,#0x6d6f`="om"）。只改常量会拼出 `xxx.tipb5.com`/`xxx.tipb5.tom` 之类的坏域名。
  必须同时补丁立即数：0x89ebc8/0x89ebcc（→".top"）与 0x89ee98（→"op"）。
  MOVZ/MOVK 编码：`0x52800000|imm16<<5|Rd` / `0x72A00000|imm16<<5|Rd`（LSL#16）。
- 拷贝序列边界（动态覆盖 hook 的落点）：游戏 0x89ebb8..0x89ebe8（槽位 sp+0x1b8）、
  认证 0x89ee88..0x89eeb4（槽位 sp+0x1a0）。

**阶段二（待做）：UI 服务器地址行 + 动态覆盖**
- CSB 克隆 username_field 为 server_field（flatbuffer 重写）或运行时注入创建 TextField；
  确认按钮回调读 server_field 文本写 /sdcard/ArcaeaData/server.txt
- 动态 host：hook 配置构造器的字符串拷贝点（0x89ebd0 / 0x89ee9c 附近内联 ldp/str q 拷贝），
  改调用洞函数从 server.txt 读值填充 SSO buffer（无值回落常量）。
- 已知控件访问模式：`vfunc+528(getChildByName)`、`sub_1827A68`(占位文本)、`sub_113DC94`(设文本)。

**失败经验（勿重蹈）**：
1. ❌ concat 钩（sub_1751960 = base+endpoint 通用拼接器）——对 auth/login 的 URL 构造无效
   （a2 base 形态既不含 "lowiro" 也不含 "://"，URL 拼接另有路径）。
2. ❌ ELF 手术（PT_NOTE→LOAD / PHDR 重排 / 追加段）——雷电 ARM 转译层（libnb/houdini）拒绝加载，
   报 "Could not find 'libandroid.so'... only found: []"（AppActivity.onCreate 包装的 UnsatisfiedLinkError）。
   **代码洞只能放在既有 RX 段内**（本工程用 0x4b3c28 的 compiler-credits 死字符串区）。
3. ❌ NOP 掉 exit(0)——相邻冷路径是 `bl __stack_chk_fail`，跌进去 abort（"stack corruption"）。
   正确做法：`B` 到正常收尾（0x847864）。
4. ⚠️ keystone ARM64 不认 `;` 开头的注释行（当指令解析报 KS_ERR_ASM_INVALIDOPERAND）——汇编前过滤注释。
5. ⚠️ fgets 参数序：x0=buf, x1=n, x2=FILE*（弄反直接 SIGSEGV）。
5b. 🔥 **fopen 的 mode 是字符串指针不是字符**：压栈时常把 "r" 改成 `mov w1,#0x72` 省 4 字节
   ——运行时 `__sflags` 按指针解引用 0x72（'r' 的 ASCII）→ SIGSEGV fault addr 0x72，
   栈顶特征 `__sflags ← fopen+26`。mode 必须是 `"r\0"` 数据区串的地址（adrp+add）。
   同理 fwrite/fread 的 size/nmemb 是整数 ✓、fopen 的两个参数都是指针 ✓。
6. ⚠️ 雷电/模拟器 UI 输入通道：Cocos TextField 只接受"粘贴"级输入（type 动作=一次粘贴），
   adb input text / 键盘事件均无效；且粘贴内容=安卓侧剪贴板快照，宿主 Set-Clipboard 不同步。
7. ⚠️ **104 错误来源判定法**：官方服务器与私服都可能返回 104（"用户名或密码错误"），
   游戏还可能**缓存 104 本地重复显示**（CF 隧道实时日志显示点击零流量）。
   判定登录请求是否真的发出，必须用 **CF 隧道实时日志**（隧道详情→实时日志）或服务器 docker logs 双向对照。
8. ✅ host 等长改写已生效（"无法连接至服务器"(3) 变为可连接——错误 3 = 连接失败即 host 未解析）；
   arcaea-api / arc-auth 双主机经 CF 隧道 health 200 已验证。

## P4 TLS pinning（待做，预期低成本）

全局构造（0x89e9xx 区）为两个 host 建 pin 表：
- `arcapi-v4.lowiro.com`（SSO 常量 0x59f1d0，首字节 0x28 为长度编码）
- `auth-v2.lowiro.com`（SSO 常量 0x57199f）
各 8 个 base64 SPKI SHA-256 pin（如 `C5+lpZ7tcVwmwQIMcRtPbsQtWLABXhQzejna0wHFr8M=`）。
pin 表按 host 键控（map at `xmmword_1C708E0` 等）→ **自定义 host 应无 pin 条目，
大概率直接跳过校验**。若实测仍拒绝，回退方案：找 pin 比较函数 NOP。

## P5 ArcaeaData 资源外置（P5a 已出包，待真机验证）

**P5a 文件内容加载钩（已实现）**：
- 目标：`sub_1A581B0`（0x1a581b0）= 文件内容加载器虚函数（208 字节单例 vtable `off_1B42740`+0x28，
  经 .rela.dyn 的 R_AARCH64_RELATIVE 重定位解析：文件里 vtable 是空槽，addend 即目标 VA）。
  签名：`void f(std::string* ret@x8, this* x0, filename* x1)`。
- 代码洞（0x4b3c68，compiler-credits 死字符串区）：拼 `/sdcard/ArcaeaData/<filename>` →
  存在则整文件读入并按 libc++ SSO/堆布局构造 ret 字符串后直接返回；不存在/失败则还原现场跳回
  0x1a581b4（补跑原函数序言 `sub sp,#0x40`）。
- 覆盖：songs/songlist|packlist|unlocks、*.aff 谱面、一切走该加载器的文本资源。
  **自制谱结构**：`/sdcard/ArcaeaData/songs/<songid>/`（aff/音频）+ `/sdcard/ArcaeaData/songs/songlist` 等。
- ✅ **P5b 路径解析钩（已实现）**：hook `0x91c898`（同单例 vfunc10 = 名字→真实路径解析器，
  sub_1898BD4 磁盘源经它取路径后 fopen）。洞 2：`/sdcard/ArcaeaData/<name>` 存在则返回该路径，
  否则原逻辑。**音频（FMOD）/贴图/一切走此解析器的资源全部覆盖**——自制谱完整支持（音频+谱面）。
  注：vfunc31（+248）会对路径二次变换，实测若有异常再补钩。

## P6 armeabi-v7a 32 位补丁（调研归档，封盘）

- ✅ 已定位：MD5 期望常量 0x3f9664/0x41cbfe，其指针全局 0x11a7968/0x11a7970（经 .rel.dyn
  R_ARM_RELATIVE 原位 addend）；ELF32 头字段偏移注意：e_shoff@32、e_shentsize@46、
  e_shnum@48、e_shstrndx@50（与 ELF64 不同！）。
- ❌ 未解：三个 songs/* 字符串（0x3e6f0b 等）的代码引用机制——非字面池、非 movw/movt、
  非原位 addend；`.rel.dyn` 是 REL 型（无显式 addend）；PLT 槽位公式未验实。
- **封盘理由**：目标设备全部 arm64（雷电走 arm64 转译；主流真机 arm64），
  32 位仅影响 Android ≤8 的老设备；继续投入边际价值低。
  恢复研究的入口：从 v7a 的 `bl exit` 行为学定位（exit@plt 槽位待用 GOT 反查法确认）
  或用 IDA 直接加载 v7a 副本分析。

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
