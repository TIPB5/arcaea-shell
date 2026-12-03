# Arcaea 客户端 API 协议规格（基于私服逆向实现汇总，面向服务端复刻）

> 调研对象：Arcaea 官方客户端（7.x，含 7.3.1c 提取的端点字符串）与社区私服实现。
> 主要依据：**Lost-MSth/Arcaea-server**（Flask/Python，当前版本 v2.13.0.x，官方声明支持 **Arcaea 6.8.0 ~ 7.1.0**）、**Moli13337/Arcaea-6.15.0c**（Lost-MSth 系 6.15.0c 定制版）、MisakaRehana/ArcaeaServer2（ASP.NET Core，开发中）、cc004/Arcapi（ASP.NET）。
> 所有字段名均摘自上述仓库真实源码（server/ 路由层 + core/ 业务层），每节标注源文件。
> 约定：`?` = 私服未实现、按客户端行为推断；「7.x 新增」= 该字段/端点在旧私服（3.x/4.x 时代）不存在、由 6.x/7.x 客户端新增。

---

## 0. 全局约定

### 0.1 主机与 URL 前缀

| 项目 | 值 | 来源 |
|---|---|---|
| 游戏数据 API | `arcapi.lowiro.com` / `arcapi-v3.lowiro.com` | 客户端字符串 / MoliPatch 补丁目标 |
| 账号 API | `auth-v2.lowiro.com` / `auth.lowiro.com` | 客户端字符串 / MoliPatch 补丁目标 |

**重要（复刻服务器必看）**：官方客户端请求的完整路径不是裸的 `auth/login`，而是带一个**随版本变化的混淆前缀**：

```
https://arcapi-v3.lowiro.com/<API_PREFIX>/auth/login
```

Lost-MSth 的 `core/config_manager.py` 中：

```python
GAME_API_PREFIX = ['/brieflywingtip/41', '/']   # v2.12.1.15 起（对应 Arcaea 7.0/7.1）
# 上一版本为 '/steeptennis/40'（对应 6.8~6.x）
OLD_GAME_API_PREFIX = []
```

即：**6.x 后期前缀 `/steeptennis/40`，7.0/7.1 前缀 `/brieflywingtip/41`**；7.3.1c 的前缀需要在 `libcocos2dcpp.so` 里另行确认（提取端点字符串的同一数据区里找 `<word>/<两位数字>` 形态的字符串，它与 `auth/login` 等相对路径一起出现）。私服通常同时把路由挂在 `/` 下兼容所有版本（Moli README 明确建议 `GAME_API_PREFIX='/'`）。

### 0.2 请求头（所有游戏 API）

| 头 | 取值 | 说明 |
|---|---|---|
| `Authorization` | 登录时 `Basic base64("<name>:<password>")`；其余接口 `Bearer <access_token>` | 私服解法：`base64.b64decode(auth[6:])` 切 `name:password`；token 取 `auth[7:]`（`server/auth.py`） |
| `AppVersion` | 如 `7.1.0c` | 版本白名单校验，不合法返回 error_code 5（`server/func.py:header_check`） |
| `DeviceId` | 设备标识 | 登录/注册/下载限流使用 |
| `Content-Type` | **`application/x-www-form-urlencoded`（绝大多数 POST）**；`application/json`（multiplayer 系列、`score` 的 room 字段之外的 body） | 私服用 `request.form` 解析，说明官方客户端提交表单编码；`multiplayer/*` 用 `request.json`（`server/multiplayer.py`） |
| `ContentBundle` | 热更新包版本号，如 `x.y.z` | 仅 GET 请求校验：与服务器记录的最大 bundle 版本不一致 → error_code 11（"有游戏内容需要更新"） |

> 注意：用户拿到的字符串里写 `Content-Type: application/json` 是 .so 里的通用常量；私服实测客户端按表单编码提交 user/score/purchase 类接口，JSON 只用于 multiplayer 与部分新接口。实现时两种解析器都留。

### 0.3 响应信封

```jsonc
// 成功（除 auth/login 外几乎所有接口）
{ "success": true, "value": <T> }        // server/func.py: success_return

// auth/login 成功（扁平结构，无 value 包装）
{ "success": true, "token_type": "Bearer", "user_id": 2000001, "access_token": "<base64 token>" }

// 失败
{ "success": false, "error_code": <int>, "extra": { ... } }   // extra 可选
```

token 生成方式（`core/user.py:UserLogin.login`）：`base64(sha256(str(user_id)+str(now_ms)+urandom(8)))`，44 字符 base64，存入 `login` 表，无过期机制；被顶号/失效返回 error_code **-4**。

### 0.4 错误码表（`server/func.py` 注释，官方文案对应）

```
-7  处理交易时发生了错误        -5  所有的曲目都已经下载完毕
-4  您的账号已在别处登录        -3  无法连接至服务器
 2  服务器正在维护              5  请更新 Arcaea 到最新版本
 9  新版本请等待几分钟         11  有游戏内容需要更新，即将返回主界面
100 无法在此 IP 登录           101 用户名占用               102 电子邮箱已注册
103 已有一个账号由此设备创建   104 用户名密码错误           105 24小时内登入两台设备
106/121 账户冻结               107 你没有足够的体力          108 用户不存在(内部)
113 活动已结束                 114 该活动已结束，成绩不提交  115 无效邮箱
120 封号警告                   122 账户暂时冻结              123 账户被限制
124 今天不能再用此 IP 创建账号 150 你已被限制使用此功能      151 目前无法使用此功能
160 账户未邮箱认证             161 账户认证过期              401 用户不存在
403 无法连接至服务器           501/502/-6 此物品目前无法获取 504 无效的序列码
505 此序列码已被使用           506 你已拥有了此物品          601 好友列表已满
602 此用户已是好友             604 你不能加自己为好友        903 下载量超限(24h后重试)
905 请等待 24 小时再使用此功能 910 重发验证邮件需等 x 分钟(extra: retry_at)
1001 设备数量达到上限          1002 此设备已使用过此功能     1201 房间已满
1202 房间号码无效              1203 请更新 Arcaea 至最新版   1205 此房间目前无法加入
9801 下载歌曲时发生问题        9802 保存歌曲时发生问题       9803 下载已取消
9905 没有在云端发现任何数据    9907 更新数据时发生问题       9908 服务器只支持最新版本
其它 → 发生未知错误（HTTP 500）
```

HTTP 状态码：常规错误 200/400/403/404（私服用 `e.status`），429 用于限流（bundle 下载）。

---

## 1. 端点总表（方法 / 请求 / 响应）

以下 `value` 均为 `{"success":true, "value": ...}` 中的 value。来源文件标注为 `Lost-MSth:<file>` 或 `Moli:<file>`。

### 1.1 认证 / 账户

#### `POST auth/login` — 登录（`server/auth.py`）

- 请求头：`Authorization: Basic base64(name:password)`、`AppVersion`、`DeviceId`
- 请求体（form）：`grant_type=<任意>`（只检查存在，值不校验）
- 响应（扁平）：

```json
{ "success": true, "token_type": "Bearer", "user_id": 2000001, "access_token": "BASE64TOKEN==" }
```

- 失败：104（用户/密码错）、105（多设备，extra: `{"remaining_ts": <ms>}`）、106（封禁）、123（限流）

#### `POST auth/login/oauth/` — OAuth 登录（Moli `server/auth.py:login_oauth`）

- 私服一律返回 error_code 151。官方实现细节未知（Google/Apple 账号换取 token）。

#### `POST account/oauth`（等价 `POST user`）— 注册（`server/user.py:register`，双蓝图同函数）

- 请求体（form）：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `name` | str | ✓ | 3~16 字符，唯一（占用→101） |
| `password` | str | ✓ | 8~32 字符 |
| `email` | str | ✓ | 4~64，含 @ 与 .，唯一（占用→102） |
| `device_id` | str | | 缺省 `'low_version'` |
| `is_allow_marketing_email` | "true"/"false" | | |

- 响应：`{"user_id": 2000001, "access_token": "..."}`（注册后自动登录，token 同上）
- 服务端生成：`user_id` 从 2000001 自增；`user_code` 9 位随机数字；初始搭档 char 0/1；密码存储 SHA-256。

#### `POST account/me/request_delete`（等价 `POST user/me/request_delete`）— 注销账号

- 响应：`{"user_id": <id>}`；私服可用配置关闭（返回 151/404）。

#### `POST user/email/resend_verify`、`POST user/verify`、`POST account/...` 同名 — 邮箱验证

- 私服 stub：151 或 `{"verification_status": "verified"}`（Moli）。

### 1.2 用户信息与设置

#### `GET user/me` — 用户全量信息（`core/user.py:UserInfo.to_dict`，**实现服务器最重要的响应**）

```jsonc
{
  "is_aprilfools": false,
  "curr_available_maps": [ { /* Map.to_dict，见 §5 */ } ],
  "character_stats": [ {
      "character_id": 0, "name": "...", "is_uncapped": false,
      "is_uncapped_override": false,
      "uncap_cores": [ {"type":"core","id":"core_generic","amount":5, ...} ],
      "skill_id": "gauge_easy", "skill_id_uncap": null,
      "skill_unlock_level": 1, "skill_requires_uncap": false,
      "frag": 50.0, "prog": 50.0, "overdrive": 50.0,
      "level": 1, "exp": 0.0, "level_exp": 25000, "max_level": 20
  } ],
  "friends": [ /* 见 §8 */ ],
  "settings": {
    "favorite_character": -1,
    "is_hide_rating": false,
    "max_stamina_notification_enabled": false,
    "mp_notification_enabled": true,
    "is_allow_marketing_email": false
  },
  "user_id": 2000001,
  "name": "player",
  "user_code": "123456789",
  "display_name": "player",
  "ticket": 0,                      // Memories
  "character": 0,                   // 当前出战搭档 id
  "is_locked_name_duplicate": false,
  "is_skill_sealed": false,
  "current_map": "map_id",          // 当前世界地图
  "prog_boost": 0,
  "beyond_boost_gauge": 0.0,        // 7.x 新增（BYD boost）
  "kanae_stored_prog": 0.0,         // 7.x 新增（Kanae 技能储存进度）
  "next_fragstam_ts": 0,
  "max_stamina_ts": 0,
  "stamina": 12,
  "world_unlocks": ["scenery_chap1", ...],   // 解锁的场景
  "world_songs": ["babaroque", ...],          // 世界模式解锁曲
  "singles": ["song_id", ...],                // 已购单曲
  "packs": ["pack_id", ...],                  // 已购曲包
  "characters": [0, 1, 5, ...],               // 拥有的搭档 id 列表
  "cores": [ {"core_type":"core_generic","amount":5} ],
  "recent_score": [ { /* Score.to_dict + best_clear_type，见 §3 */ } ],
  "max_friend": 50,
  "rating": 1234567,                // 7.0 起 PTT = 真实值×1000（旧版 ×100）
  "join_date": 1600000000000,
  "global_rank": 0,
  "country": "",
  "course_banners": ["course_banner_1", "online_banner_2024_06", ...],
  "world_mode_locked_end_ts": -1,
  "locked_char_ids": [],
  "user_missions": [ {"mission_id":"...","status":0} ],   // 任务状态
  "pick_ticket": 0,
  "custom_banner": "",              // 6.x/7.x 资料卡名片
  "insight_state": 0,               // 7.x 新增：0~2 不可选 / 3 技能激活 / 4 未激活 / 5 激活可选 / 6 未激活可选
  "has_email": true,
  "is_profile_public": true,        // 6.x/7.x
  "showcase_characters": [-1,-1,-1] // 6.x/7.x 展示搭档
  // 官方还可能带 enabled_features: [{"feature":"paymentlink","metadata":["USA"]}]（私服注释保留）
}
```

#### `POST user/me/toggle_invasion`（7.x 新增，Insight 入侵技能）

- 响应：`{"user_id": <id>, "insight_state": <int>}`

#### `POST user/me/character` — 切换出战搭档

- form：`character=<int>`、`skill_sealed="true"/"false"`
- 响应：`{"user_id":..., "character": <id>}`

#### `POST user/me/character/<character_id>/toggle_uncap` — 觉醒开关

- 响应：`{"user_id":..., "character": [<character_dict>]}`（`character` 是数组！）

#### `POST user/me/character/<character_id>/uncap` — 首次觉醒

- 响应：`{"user_id":..., "character": [<character_dict>], "cores": [{"core_type":..., "amount":...}]}`

#### `POST user/me/character/<character_id>/exp` — 以太之滴升级

- form：`amount=<int>`（消耗 core_generic 数量）
- 响应：同上（character 数组 + cores）

#### `POST user/me/profile` — 资料卡（6.x/7.x）

- form：`is_profile_public="true"/"false"`、`sc_char_1` `sc_char_2` `sc_char_3`（int，展示搭档，-1 为空）、`banner=<online_banner_...>`、（`world_unlock` 已废弃）
- 响应：

```json
{ "is_profile_public": true, "showcase_characters": [1,2,3], "world_unlock": "", "custom_banner": "online_banner_2024_06" }
```

#### `POST user/me/setting/<set_arg>` — 设置项

- `<set_arg>` ∈ `mp_notification_enabled` | `is_hide_rating` | `favorite_character` | `is_allow_marketing_email` | `max_stamina_notification_enabled`
- form：`value`（favorite_character 为 int，其余为 `"true"/"false"`）
- 响应：完整 `user/me` to_dict

#### `POST user/me/world_unlock`（Moli `server/user.py`）

- 世界模式解锁入口；私服直接返回完整 `user.to_dict()`。

#### `GET user/me/migration_code`（7.x 新增，账号迁移码）

- 私服 stub：151。官方：返回迁移码用于账号数据转移（响应结构未知）。

### 1.3 云存档 `user/me/save`（详见 §4）

- `GET user/me/save` → `SaveData.to_dict()`（结构见 §4）
- `POST user/me/save` → form 字段 8 组 `*_data` + `*_checksum`（md5），响应 `{"user_id":...}`
- 无云端数据时 GET 报 error_code 9905。

### 1.4 成绩（详见 §2/§3）

| 端点 | 方法 | 说明 |
|---|---|---|
| `score/token` | GET | 普通模式成绩 token，响应 `{"token": "..."}` |
| `score/token/world` | GET | 世界模式 token（query 参数见 §2） |
| `score/token/course` | GET | 课题模式 token（`course_id`、`previous_token`、`use_course_skip_purchase`） |
| `score/song` | POST | 成绩提交（字段见 §2） |
| `score/song` | GET | 全球 Top20（query: `song_id`、`difficulty`） |
| `score/song/me` | GET | 我的排名（含 rank=-1 附近窗口） |
| `score/song/friend` | GET | 好友榜（≤50） |

`score/token/course` 响应：

```json
{ "stamina": 12, "max_stamina_ts": 0, "token": "...", "status": "created" }  // created | cleared | failed
```

`score/token/world` 响应（7.x 字段居多）：

```jsonc
{
  "stamina": 12, "max_stamina_ts": 0, "token": "...",
  "play_parameters": {
     "skill_ilith_ivy": ["frag","prog","over", ...],  // 服务器预掷技能随机序列
     "invasion_start": true                            // 或 "invasion_hard": true
  }
}
```

### 1.5 世界模式

| 端点 | 方法 | 请求 | 响应 |
|---|---|---|---|
| `world/map/me` | GET | — | `{"maps": [<UserMap>, ...]}` 全部地图进度 |
| `world/map/me` | POST | form `map_id` | 进入地图，返回该图信息 |
| `world/map/me/<map_id>` | GET | — | 单图完整信息（含 steps/rewards） |

进度计算（`core/world.py:WorldPlay`）：`base_progress = 2.5 + 2.45 * sqrt(song_rating)`，再乘 `stamina_multiply * fragment_multiply/100 * (prog_boost_multiply/100+1)` 与搭档倍率。

### 1.6 好友（详见 §8）

| 端点 | 方法 | 请求 form | 响应 value |
|---|---|---|---|
| `friend/me` | GET | — | `{"friends": [...]}` |
| `friend/me/add` | POST | `friend_code`（9 位数字） | `{"user_id", "updatedAt", "createdAt", "friends": [...]}` |
| `friend/me/delete` | POST | `friend_id` | 同上 |

### 1.7 任务 / 礼物 / 兑换

| 端点 | 方法 | 请求 | 响应 |
|---|---|---|---|
| `mission/me/clear` | POST | form `mission_1`、`mission_2`…（任务 id 列表） | `{"missions": [{"mission_id","status","request_id"}]}` |
| `mission/me/claim` | POST | 同上 | `{"missions":[{...含 items}], "user": <完整 user dict>}` |
| `present/me` | GET | — | `{"presents":[{...}]}`（私有礼物列表） |
| `present/me/claim/<present_id>` | POST | — | 领取，返回 items/user 信息 |
| `purchase/me/redeem` | POST | form `code` | `{"coupon": "fragment<n>"}`（兑换码） |

present 条目结构（`core/present.py`）：`{"present_id", "expire_ts", "description", "items": [{"item_id","type","amount"}]}`。

### 1.8 购买 / 支付

| 端点 | 方法 | 请求 form | 响应 value |
|---|---|---|---|
| `purchase/bundle/pack` | GET | — | `PurchaseList.to_dict_list()`（见下） |
| `purchase/bundle/single` | GET | — | 同上（单曲） |
| `purchase/bundle/bundle` | GET | — | `[]`（捆绑包，私服未实现内容） |
| `purchase/me/pack` | POST | `pack_id` 或 `single_id`、（`is_ticket`） | `{"user_id","ticket"}`（扣 Memories/残片后余额） |
| `purchase/me/item` | POST | `item_id`（如 world boost / stamina） | `{"user_id","ticket", ...}` |
| `purchase/me/stamina/fragment` | POST | （路径参数 `buy_stamina_type=fragment`） | `{"stamina","max_stamina_ts",...}`；905 = 24h 冷却 |
| `purchase/me/friend/fragment` | ? | 残片购买好友位 | 私服未实现，推断返回 `{"user_id","max_friend"...}` |
| `purchase/me/ticket`、`purchase/me/ticket/restore` | ? | Memories 购买/恢复 | 私服未实现，推断返回 `{"ticket": <余额>}` |
| `purchase/paymentlink` | ? | 获取支付链接 | 私服未实现；对应 `user/me` 里 `enabled_features` 的 `paymentlink` 特性开关 |

`Purchase.to_dict`（`core/purchase.py`）：

```json
{
  "name": "pack_id",
  "price": 500,
  "orig_price": 500,
  "items": [ {"type":"pack","id":"...","is_available":true}, {"type":"core","id":"core_generic","amount":5} ],
  "discount_from": 1600000000000,   // 可选
  "discount_to": 1600000000000,     // 可选
  "discount_reason": "pick_ticket"  // 可选
}
```

### 1.9 歌曲下载 `serve/download/me/song`（详见 §6）

- GET，query：`sid=<song_id>`（可重复）、`url=true|false`
- 响应见 §6；实际文件经 `GET /download/<song_id>/<file_name>?t=<token>`（或 nginx/S3 重定向）获取。

### 1.10 内容热更新 `game/content_bundle`（详见 §7）

- GET，headers：`AppVersion`、`ContentBundle`、`DeviceId`
- 响应：`{"orderedResults": [<ContentBundle>, ...]}`

### 1.11 7.x 解锁 / 剧情（全部为 7.x 新增，`server/others.py`）

| 端点 | 方法 | 响应 |
|---|---|---|
| `unlock/me/awaken_maya` | POST | `{"user_id", "updated_characters": [<char>]}` |
| `unlock/me/konzetsu_saya` | POST | `{"characters": [...]}`（旧版返回 `{}`） |
| `unlock/me/konzetsu_insight` | POST | `{"characters": [...]}` |
| `insight/me/complete/<pack_id>` | POST | `{"insight_state": <int>}`；`pack_id ∈ {eden_append_1, lephon}` |
| `finale/progress` | GET | `{"percentage": 100000}`（世界 boss 血条） |
| `finale/finale_start` / `finale/finale_end` | POST | `{}`（终章剧情解锁搭档 55 / 5） |

### 1.12 多人游戏 Link Play（`server/multiplayer.py`；body 为 JSON）

| 端点 | 方法 | 请求 | 响应 |
|---|---|---|---|
| `multiplayer/me/room/create` | POST | JSON `{"clientSongMap": ...}` | 房间信息 + `endPoint`（UDP/TCP 地址） |
| `multiplayer/me/room/join/<room_code>` | POST | JSON `clientSongMap` | 同上 |
| `multiplayer/me/room/status` | POST | form `shareToken` | 房间状态 |
| `multiplayer/me/room/<room_code>/invite` | POST | form `to=<user_id>` | `{}` |
| `multiplayer/me/update` | POST | JSON `{"token": <int>}` | 同 create |
| `multiplayer/me/matchmaking/join/` | POST | JSON `clientSongMap` | 匹配结果或 `{status:"matching"}` |
| `multiplayer/me/matchmaking/status/` | POST | — | 每 5s 轮询 |
| `multiplayer/me/matchmaking/leave/` | POST | — | `{}` |

Link Play 实际对局走独立 UDP/TCP 服务（`linkplay_server/`，AES 加密包），HTTP 层只做房间配对并下发 `endPoint`。

### 1.13 杂项

| 端点 | 方法 | 响应 | 说明 |
|---|---|---|---|
| `game/info` | GET | `{"max_stamina","stamina_recover_tick","core_exp","curr_ts","level_steps":[{"level","level_exp"}],"world_ranking_enabled","is_byd_chapter_unlocked"}` | 系统常量下发 |
| `notification/me` | GET | `[<notification>]` | 通知 |
| `applog/me/log` | POST | `{}` | 崩溃日志上报，忽略 |
| `featurestatus/me/` | GET | ? | **所有私服均未实现**；结合 `user/me` 注释里的 `enabled_features:[{"feature","metadata"}]`，推断返回特性开关列表（如 paymentlink、if-demo-popup） |
| `compose/aggregate` | GET | 批量请求 | query `calls=<json>`：`[{"id":1,"endpoint":"/user/me?..."}]`，≤10 个；响应 `{"success":true,"value":[{"id","value"}]}`；任一失败整体 `{"success":false,"error_code","id"}`。白名单：user/me、purchase/bundle/pack、serve/download/me/song、game/info、present/me、world/map/me、score/song/friend、purchase/bundle/bundle、finale/progress、purchase/bundle/single |

---

## 2. 成绩提交流程（两段式：token → song）

### 2.1 时序

```
① GET /score/token                       普通模式
   GET /score/token/world?song_id=&difficulty=&stamina_multiply=1&fragment_multiply=100
        &prog_boost_multiply=0&beyond_boost_gauge_use=0&skill_id=&is_skill_sealed=false
   GET /score/token/course?course_id=&previous_token=&use_course_skip_purchase=false
        ↓ 响应 { token, stamina, max_stamina_ts, play_parameters?/status? }
② 玩家打完一首歌
③ POST /score/song   （form-urlencoded，携带 token 与成绩，服务端校验 submission_hash）
        ↓ 响应 { user_rating, global_rank, finale_*, [世界模式/课题模式附加块] }
```

- token 是一次性的 `songplay_token` 记录（含 song_id、difficulty、world/course 标志）；私服普通模式用硬编码 token `'1145141919810'` 直通。
- 世界模式 token 在签发时**预扣体力**并结算技能随机序列（`play_parameters`），客户端回传结果。
- 课题模式连续多首用 `previous_token` 传递链条，status: `created → (每首) → cleared/failed`。

### 2.2 `POST score/song` 请求字段（`server/score.py:song_score_post`）

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `song_token` | str | ✓ | ①返回的 token |
| `song_hash` | str | ✓ | 谱面文件 md5（服务器可比对本地 .aff） |
| `song_id` | str | ✓ | |
| `difficulty` | int | ✓ | 0=PST 1=PRS 2=FTR 3=BYD（4=ETR?） |
| `score` | int | ✓ | ≤ 10000000 |
| `shiny_perfect_count` | int | ✓ | ≤ perfect_count |
| `perfect_count` / `near_count` / `miss_count` | int | ✓ | |
| `health` | int | ✓ | -1 表示无血条模式（保护标记） |
| `modifier` | int | ✓ | 镜像/hard 等 modifier 位 |
| `clear_type` | int | ✓ | 0=Track Lost 1=Clear 2=FC 3=PM 4=Easy Clear 5=Hard Clear |
| `beyond_gauge` | int | ✓ | BYD 血条（7.x） |
| `submission_hash` | str | ✓ | 校验串，算法见 2.3 |
| `combo_interval_bonus` | int | | 7.x 技能加分，≤ all_note/150 |
| `hp_interval_bonus` | int | | 7.x |
| `fever_bonus` | int | | ≤ perfect_count*5 |
| `rank_bonus` | int | | 0~4 |
| `maya_gauge` | int | | Maya 技能（7.x） |
| `nextstage_bonus` | int | | 7.x |
| `sp_lp_win_bonus` | int | | Link Play 胜利加成（7.x） |
| `highest_health` / `lowest_health` | int | | 7.x |
| `room_code` | str | | Link Play 房间 |
| `room_total_score` / `room_total_players` | int | | Link Play 结算 |

服务器校验分数自洽：

```
calc_score = 10000000 / (perfect+near+miss) * (perfect + near/2) + shiny_perfect
|calc_score - score| < 5
```

### 2.3 `submission_hash` 算法（反作弊核心，`core/score.py:UserPlay.is_valid`）

```
x  = song_token + song_hash + song_id + difficulty + score
     + shiny_perfect_count + perfect_count + near_count + miss_count
     + health + modifier + clear_type
     (+ str(combo_interval_bonus)   // 仅当该字段存在
y  = str(user_id) + song_hash
submission_hash = md5( x + md5(y) )        // 全部小写 hex
```

可选校验：服务器若持有该谱面文件，比对 `song_hash == md5(<song_id>/<difficulty>.aff)`。

### 2.4 `POST score/song` 响应（`UserPlay.to_dict`）

普通模式：

```json
{
  "user_rating": 1234567,
  "global_rank": 0,
  "finale_challenge_higher": false,
  "finale_play_value": 9.065
}
```

世界模式追加（`WorldPlay.to_dict`，7.x 字段众多）：

```jsonc
{
  "rewards": [ {"items":[<item>], "position": 3} ],
  "exp": 1200.0, "level": 12,
  "base_progress": 12.34,
  "progress": 15.67,
  "progress_partial_after_stat": 13.0,
  "character_bonus_progress": 1.5,
  "character_bonus_progress_normalized": 1.5,
  "partner_adjusted_prog": 1.0,
  "user_map": {
    "user_id": 1, "map_id": "...", "curr_position": 4, "curr_capture": 12.5,
    "prev_position": 3, "prev_capture": 0, "is_locked": false, "beyond_health": 0,
    "steps": [ {"position":3,"capture":10,"items":[...],"restrict_type":null,...} ]
  },
  "char_stats": {"character_id":0,"frag":50,"prog":50,"overdrive":50
      ,"prog_skill_increase":0.0,"prog_tempest":0.0,"skill_state":"..."},
  "current_stamina": 11, "max_stamina_ts": 0,
  "world_mode_locked_end_ts": -1,
  "beyond_boost_gauge": 0,
  "progress_before_sub_boost": 15.67,
  "progress_sub_boost_amount": 0,
  "partner_multiply": 1.0,
  "kanae_added_progress": 0.0, "kanae_stored_progress": 0.0,
  "stamina_multiply": 2,        // 仅当 !=1
  "fragment_multiply": 100      // 仅当 !=100
}
```

---

## 3. Rating / PTT 计算规则

### 3.1 单曲 rating（官方公式，私服 `core/score.py:Score.calculate_rating` 与官方一致）

设谱面定数 `const`（chart constant，服务器数据库按 ×10 整数存储）：

```
score >= 10,000,000 (PM) : rating = const + 2
9,800,000 <= score < 10M : rating = const + 1 + (score - 9,800,000) / 200,000
score < 9,800,000        : rating = const + (score - 9,500,000) / 300,000，下限 0
```

- 分数档位系数：**950 万以下每 30 万分 +1.0 潜力；980 万~1000 万每 20 万分 +1.0**；PM 直接 +2。
- 低于 950 万为负偏移，最低 0（unrank：定数 ≤0 时 rating = -1，不计入）。
- **7.x 新增 clear bonus**：`clear_type != 0` 时 rating += 0.2（Lost-MSth `CLEAR_BONUS = 0.2`，2026-08 "New PTT" 提交，声明 "ONLY for Arcaea 7.0.0"）。

### 3.2 总 PTT（Potential）

**旧公式（≤6.x，社区公认）**：

```
PTT = (Σ best30 rating + Σ recent10 rating) / 40
```

- best30：全账号 rating 最高的 30 个成绩；
- recent10：最近 30 次游戏记录（recent30）中**每谱面取最高**后 top10 之和；
- 未满 30/10 个按实际数量算（等效分母仍为 40，会拉低）。
- recent30 的替换规则：新成绩若 rating 高于池中最低则替换；同谱面只保留一条参与 recent10 计算（去重取最大）；"保护成绩"（PM、≥980 万、new best 保护）替换规则更宽松。

**新公式（7.0+，Lost-MSth v2.12.1.15 "New PTT" 实现，README："支持新版潜力值机制，增加 Best 10、Best 50 权重和通关加成"）**：

```
PTT = BEST50_WEIGHT * Σbest50 + BEST10_WEIGHT * Σbest10      // 默认权重各 1/60
    （+ CLEAR_BONUS 0.2 已计入每条成绩的 rating）
```

即 **top50 全量 + top10 再计一次，除以 60**；recent10 不再参与。配置项保留四权重可调（`BEST30_WEIGHT / RECENT10_WEIGHT / BEST10_WEIGHT / BEST50_WEIGHT`）。
注意：7.0 起协议里的 `rating` 字段为 **真实值 ×1000**（旧版 ×100）。

### 3.3 score_v2（世界排行榜用，`calculate_score_v2`，非 PTT）

```
shiny_ratio = shiny / note_count
score_ratio = (perfect + near/2)/note_count + shiny/1e7
acc_rating   = clamp(shiny_ratio - 0.9, 0, 0.095) / 9.5 * 25
score_rating = clamp(score_ratio - 0.99, 0, 0.01) * 75
score_v2     = const * (acc_rating + score_rating)
```

### 3.4 成绩评级/状态枚举

- grade：≥990 万 EX+(6)、≥980 万 EX(5)、≥950 万 AA(4)、≥920 万 A(3)、≥890 万 B(2)、≥860 万 C(1)、其余 0
- clear_type → state：3(PM)=5、2(FC)=4、5(Hard)=3、1(Clear)=2、4(Easy)=1、0(Lost)=0

---

## 4. `user/me/save` 云存档结构

### 4.1 POST（上传，`server/user.py:cloud_post`）

form 字段（8 组，每组 `*_data` + `*_checksum`；`checksum = md5(data字符串)`，服务器校验不符报 9907 类错误）：

```
scores_data          scores_checksum
clearlamps_data      clearlamps_checksum
clearedsongs_data    clearedsongs_checksum
unlocklist_data      unlocklist_checksum
installid_data       installid_checksum
devicemodelname_data devicemodelname_checksum
story_data           story_checksum
finalestate_data     finalestate_checksum        // 6.x 新增（finale 章节）
```

`*_data` 是 JSON 字符串，包装层二选一：
- 列表型（scores/clearlamps/clearedsongs/unlocklist/story）：`{"": [ ... ]}`
- 标量型（installid/devicemodelname）：`{"val": "..."}`

各 blob 内部条目（`core/operation.py` 交叉验证）：

| blob | 条目结构 |
|---|---|
| `scores` | `{"song_id","difficulty","score","shiny_perfect_count","perfect_count","near_count","miss_count","health","modifier","time_played"}` |
| `clearlamps` | `{"song_id","difficulty","clear_type"}` |
| `clearedsongs` | 已通关曲目列表 |
| `unlocklist` | `{"unlock_key":"<song|...|...>","complete":<int>}`（如 `"aegleseeker|2|3|..."` 复合解锁键，complete 为进度阈值：1/3/6/10/100/999） |
| `story` | `{"c":bool,"r":bool, ...}`（章节完成/已读） |
| `installid` | UUID 字符串 |
| `devicemodelname` | 设备名字符串 |
| `finalestate` | 竖线拼接串：`"0|100|<switch...>|1337"`（终章开关状态，6.x 新增） |

### 4.2 GET（下载，`core/save.py:SaveData.to_dict`）

```json
{
  "user_id": 2000001,
  "story":          {"": [<story条目>]},
  "devicemodelname": {"val": "..."},
  "installid":       {"val": "..."},
  "unlocklist":      {"": [...]},
  "clearedsongs":    {"": [...]},
  "clearlamps":      {"": [...]},
  "scores":          {"": [...]},
  "version":         {"val": 1},
  "createdAt":       1600000000000,
  "finalestate":     {"val": "..."}
}
```

- `user_id` 与 `createdAt`（ms 时间戳，每次上传更新）在最外层。
- 无数据 → error_code 9905。
- 私服 `SAVE_FULL_UNLOCK` 会伪造 installid、全解锁 unlocklist（含 Link Play 贴纸 `Constant.STICKER_UNLOCK_KEY`）和 finalestate。

> 注意：云存档只是**分数/解锁/剧情等客户端侧数据**；搭档、世界模式进度、体力、购买项等服务器侧数据不在 save 里，而在 `user/me` 响应中。

---

## 5. 世界模式地图结构

`Map.to_dict`（`core/world.py:198`）：

```jsonc
{
  "map_id": "chapter1_map1",
  "is_legacy": false, "is_beyond": false, "is_breached": false,
  "beyond_health": 0,
  "character_affinity": [0, 1], "affinity_multiplier": [1.0, 1.5],
  "chapter": 1,
  "available_from": 0, "available_to": 0,
  "is_repeatable": true,
  "require_id": null, "require_type": null, "require_value": null,
  "coordinate": "...", "custom_bg": null,
  "stamina_cost": 2,
  "steps": [ {
      "position": 0, "capture": 10,
      "items": [ {"type":"core","id":"core_generic","amount":1} ],
      "restrict_type": "song_id", "restrict_id": "song", "restrict_difficulty": 2,
      "step_type": [...], "speed_limit_value": 0, "plus_stamina_value": 0
  } ],
  "rewards": [ {"items":[...], "position": 3} ]
}
```

用户地图（`UserMap.to_dict`）附加：`curr_position`、`curr_capture`、`is_locked`、`user_id`。
地图数据来源：私服用 `database/map/*.json`（Lost-MSth），客户端另有本地 map 数据（`unlocks`/地图定义随 assets 或 content bundle 下发）。

---

## 6. `serve/download/me/song` 歌曲下载协议

**响应是 URL 清单（JSON），不是二进制流**；二进制由独立下载端点提供。

GET query：`sid=<song_id>`（可重复，不给则全曲库）、`url=true|false`

`url=true` 时 value（`core/download.py:DownloadList.add_one_song`）：

```json
{
  "<song_id>": {
    "audio": {
      "checksum": "<md5>",
      "url": "https://host/download/<song_id>/base.ogg?t=<token>",
      "3": { "checksum": "<md5>", "url": ".../3.ogg?t=<token>" }
    },
    "chart": {
      "0": { "checksum": "<md5>", "url": ".../0.aff?t=<token>" },
      "2": { "checksum": "<md5>", "url": ".../2.aff?t=<token>" }
    },
    "additional_files": [
      { "checksum": "<md5>", "url": ".../video.mp4?t=<token>", "file_name": "video.mp4" }
    ]
  }
}
```

`url=false` 时同样结构但**只有 checksum**（客户端用于校验本地文件完整性）。

- 合法文件名白名单：`0.aff 1.aff 2.aff 3.aff 4.aff base.ogg 3.ogg video.mp4 video_audio.ogg video_720.mp4 video_1080.mp4`（`4.aff`=ETR?、`3.ogg`=BYD 音频、`audioOverride`）。
- `t=<token>` 为一次性下载 token（`download_token` 表，过期时间 `DOWNLOAD_TIME_GAP_LIMIT` 秒），token 无效报 403/903（限流：`DOWNLOAD_TIMES_LIMIT`，默认 3000 次）。
- 实际文件传输：私服默认 `GET /download/<song_id>/<file_name>?t=...` 直接回二进制；也支持 **nginx X-Accel-Redirect / secure_link 重定向、S3 presigned URL 302 重定向**（`core/download.py:DownloadManager`）。
- 可选校验用户解锁（`DOWNLOAD_FORBID_WHEN_NO_ITEM`）：按 packs/singles/world_songs/free 过滤可下载曲目。

---

## 7. songlist / packlist / unlocks 与 `game/content_bundle`

1. **songlist、packlist 是纯静态资源**（随客户端 assets 打包，社区从 APK 提取维护；Lost-MSth 仓库 `database/songs/songlist` 是服务器侧副本，仅用于解锁判断和下载白名单）。结构（`SonglistParser` 解析）：

```jsonc
{ "songs": [ {
    "id": "song_id",
    "set": "pack_id",                 // 所属曲包；"base" 为免费包
    "purchase": "...",                // 购买标识，空 = 非卖品
    "world_unlock": true,             // 世界模式解锁
    "remote_dl": true,                // 是否远端下载
    "difficulties": [ {"ratingClass": 0, "rating": 3, "audioOverride": false}, ... ],
    "additional_files": [ {"file_name": "video.mp4"} ]
} ] }
```

2. **unlocks（解锁列表）**：账号侧数据，保存在云存档 `unlocklist` blob（复合键 `"<song>|<difficulty>|..."` + `complete` 进度）与 `user_item` 表（singles/packs/world_songs/world_unlocks）。

3. **`game/content_bundle` = 热更新资源包**（版本化 .cb 文件 + manifest json），**不是** songlist 下发通道。响应（`core/bundle.py`）：

```json
{
  "orderedResults": [ {
      "contentBundleVersion": "1.2.3",
      "appVersion": "7.1.0",
      "jsonSize": 12345,
      "jsonUrl": "https://host/bundle_download/<token>",       // manifest
      "bundleParts": [ {"bundleSize": 1048576, "bundleUrl": "https://host/bundle_download/<token>"} ]
  } ]
}
```

- 客户端带 `ContentBundle: <当前版本>` 头；服务器按版本链（`previousVersionNumber → versionNumber`）返回需要依次下载的 bundle 列表；版本一致则空列表。
- manifest json 字段：`versionNumber`、`previousVersionNumber`、`applicationVersionNumber`、`uuid`、`totalPartitions`（7.x 支持分片多部分 bundle：`stem_0.cb, stem_1.cb...`）。
- bundle 实体为二进制 .cb（下载走 `/bundle_download/<token>`，token 与 IP/DeviceId 绑定，限流 1000 次/60 分钟）。

---

## 8. 排行榜 / 好友响应结构

### 8.1 好友条目（`core/user.py:UserInfo.friends`，`friend/me` 与 `user/me` 相同结构）

```jsonc
{
  "is_mutual": true,
  "is_char_uncapped_override": false,
  "is_char_uncapped": true,
  "is_skill_sealed": false,
  "rating": 1234567,          // is_hide_rating 时为 -1
  "join_date": 1600000000000,
  "character": 5,
  "recent_score": [ {
      "rating": 12.34, "modifier": 0, "time_played": 1600000000000, "health": 100,
      "clear_type": 3, "miss_count": 0, "near_count": 2, "perfect_count": 100,
      "shiny_perfect_count": 98, "score": 10000000,
      "difficulty": 2, "song_id": "...", "song_name": "...",
      "best_clear_type": 3
  } ],
  "name": "player",
  "user_id": 2000002,
  "is_profile_public": true,
  "custom_banner": "online_banner_2024_06"    // 仅公开资料时给
}
```

按 `recent_score[0].time_played` 倒序。

### 8.2 排行榜条目（`score/song` GET /me /friend，`core/rank.py` + `UserScore.to_dict`）

```jsonc
[ {
  "rating": 12.34, "modifier": 0, "time_played": ..., "health": 100,
  "clear_type": 3, "miss_count": 0, "near_count": 2, "perfect_count": 100,
  "shiny_perfect_count": 98, "score": 10000000,
  "difficulty": 2, "song_id": "...", "song_name": "...",
  "best_clear_type": 3,
  "user_id": 2000002, "name": "player",
  "is_skill_sealed": false,
  "is_char_uncapped": true, "character": 5,
  "rank": 1                    // /me 里自己 rank=-1；无成绩窗口逻辑见 get_my_rank_parameter
} ]
```

- `GET score/song`：全球 top20；`/friend`：自己+好友 top50；`/me`：以自己为中心的窗口（前面常量 `MY_RANK_MAX_LOCAL_POSITION` / `MY_RANK_MAX_GLOBAL_POSITION`）。
- 排序：`score DESC, time_played DESC`。

---

## 9. 登录 / 注册 / token 时序汇总

```
【注册】
POST /account/oauth   (form: name, password, email, device_id?, is_allow_marketing_email?)
  ← { success, value: { user_id, access_token } }     // 注册即登录，无邮箱验证强制项

【登录】
POST /auth/login      (Authorization: Basic base64(name:password), form: grant_type=password)
  ← { success, token_type:"Bearer", user_id, access_token }

【之后所有请求】
GET/POST /user/me/... (Authorization: Bearer <access_token>, AppVersion, DeviceId, ContentBundle)
  ← { success, value: ... } ；token 失效 → error_code -4 → 客户端回到登录

【OAuth（官方账号系统）】
POST /auth/login/oauth/ 、POST /account/oauth 绑定 → 私服全部 151 stub

【token 刷新】
无 refresh token 机制；access_token 不过期（私服 login 表常驻），
官方行为疑似：-4 时客户端重新 auth/login。设备数限制（LOGIN_DEVICE_NUMBER_LIMIT=1~2），
24h 内多设备登录触发自动封禁（105，extra.remaining_ts，封禁时长 1/3/7/15/31 天递进）。
```

---

## 10. 6.x / 7.x 新增端点与字段速查

**新增端点（旧 3.x/4.x 私服没有）**：
`user/me/toggle_invasion`、`user/me/migration_code`、`user/me/profile`（showcase/banner 版）、`unlock/me/awaken_maya`、`unlock/me/konzetsu_saya`、`unlock/me/konzetsu_insight`、`insight/me/complete/<pack>`、`finale/progress`、`finale/finale_start`、`finale/finale_end`、`game/content_bundle`（多分片版）、`purchase/bundle/*`、`score/token/course`（课题模式链）、`multiplayer/me/*`（Link Play 2.0）、`applog/me/log`、`featurestatus/me/`、`compose/aggregate`。

**新增字段**：
- `user/me`：`beyond_boost_gauge`、`kanae_stored_prog`、`insight_state`、`custom_banner`、`is_profile_public`、`showcase_characters`、`user_missions`、`pick_ticket`、`course_banners`、`rating`×1000（7.0）
- `score/song` POST：`beyond_gauge`、`submission_hash`、`combo_interval_bonus`、`hp_interval_bonus`、`fever_bonus`、`rank_bonus`、`maya_gauge`、`nextstage_bonus`、`sp_lp_win_bonus`、`highest_health`、`lowest_health`、`room_*`
- `score/token/world`：`beyond_boost_gauge_use`、`skill_id`、`play_parameters`
- save：`finalestate_data/checksum`

**私服未覆盖（实现时需自行抓包确认）**：
`featurestatus/me/`、`purchase/me/ticket`、`purchase/me/ticket/restore`、`purchase/me/friend/fragment`、`purchase/paymentlink`、`auth/login/oauth/` 的真实请求/响应、`user/me/migration_code` 响应体、7.3.1c 的 API 前缀词。

---

## 11. 复刻服务器实现清单（checklist）

1. 路由挂载：`GAME_API_PREFIX`（含 7.3.1c 前缀）+ 裸路径双挂。
2. 响应信封 `{success, value}` / `{success, error_code, extra}`；`auth/login` 扁平。
3. 表单解析（urlencoded）+ JSON 解析（multiplayer）。
4. token：base64(sha256(...))，`Authorization: Bearer`；Basic 登录解码。
5. 成绩校验：分数自洽公式 + `submission_hash = md5(x + md5(user_id+song_hash))`。
6. PTT：单曲 rating 三段式（+0.2 clear bonus）；总 PTT 7.0 前后两套权重。
7. 云存档：8 组 data/checksum（md5），JSON 包装 `{"": [...]}` / `{"val": ...}`。
8. 下载：song_id→{audio, chart, additional_files} + 一次性 token URL；限流 903。
9. content_bundle：版本链 + `orderedResults` + manifest（versionNumber/previousVersionNumber/applicationVersionNumber/uuid/totalPartitions）。
10. 错误码按 §0.4 原样返回（客户端有本地化文案映射）。

---

## 12. 参考仓库 / 文件 URL 清单

**Lost-MSth/Arcaea-server**（主参考，Flask，支持 6.8.0~7.1.0）
- 仓库：https://github.com/Lost-MSth/Arcaea-server
- README：https://github.com/Lost-MSth/Arcaea-server/blob/master/README.md
- 路由层：
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/main.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/auth.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/user.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/score.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/others.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/func.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/friend.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/world.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/purchase.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/present.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/mission.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/course.py
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/server/multiplayer.py
- 核心层：
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/user.py （user/me 结构、token）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/score.py （rating 公式、submission_hash、recent30）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/save.py （云存档）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/download.py （下载/songlist）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/bundle.py （content_bundle）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/world.py （世界模式）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/rank.py （排行榜）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/character.py （character_stats）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/config_manager.py （PTT 权重、API 前缀）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/operation.py （save blob 内部结构）
  - https://github.com/Lost-MSth/Arcaea-server/blob/master/latest%20version/core/system.py （game/info）
- New PTT 提交（7.0 公式变更证据）：https://github.com/Lost-MSth/Arcaea-server/commit/06e7327ef0

**Moli13337/Arcaea-6.15.0c**（6.14.11c/6.15.0c 私服 + 客户端补丁，含迁移码/世界解锁路由与补丁细节）
- 仓库：https://github.com/Moli13337/Arcaea-6.15.0c
- README：https://github.com/Moli13337/Arcaea-6.15.0c/blob/main/README.md
- 6.14.11c 文档：https://github.com/Moli13337/Arcaea-6.15.0c/blob/main/docs/README_6.14.11c.md
- https://github.com/Moli13337/Arcaea-6.15.0c/blob/main/server/server/auth.py （登录即注册、auth/login/oauth stub）
- https://github.com/Moli13337/Arcaea-6.15.0c/blob/main/server/server/user.py （migration_code / world_unlock / account/oauth stub）

**其他**
- MisakaRehana/ArcaeaServer2（ASP.NET Core 6.0 实现）：https://github.com/MisakaRehana/ArcaeaServer2
- cc004/Arcapi（ASP.NET）：https://github.com/cc004/Arcapi
- Nekitori17/Arcaea-Private-Server-Patcher（APK 补丁：SSL pinning 绕过 + API host 重定向）：https://github.com/Nekitori17/Arcaea-Private-Server-Patcher
- TheSnowfield/BotArcAPI（社区 API，历史参考）：https://github.com/TheSnowfield/BotArcAPI
- Lxns-Network/ArcSpy（成绩爬取/上传工具）：https://github.com/Lxns-Network/ArcSpy
- starskyer/Arcaea-Uploader（Lost-MSth 服务器热更新工具）：https://github.com/starskyer/Arcaea-Uploader

---

*报告由社区私服源码交叉整理；标 ? 处为推断未核对官方服务器行为。*
