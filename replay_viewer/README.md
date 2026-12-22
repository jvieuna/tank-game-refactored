# TankGo 离线回放 viewer

把赛场公开静态页面扒到本地，改成**只读本地 replay 文件**的离线播放器。
用途仅限**离线观看我们自己的对局（714 / 714a）**；不连线上 API、不登录、不上传、不写线上数据。

## 1. 目录里有什么

| 文件 | 作用 |
|---|---|
| `offline.html` | 离线入口页（赛场 `index.html` 的副本，脚本指向 `app.offline.js`） |
| `app.offline.js` | 赛场 `app.js` 的离线补丁版：去掉登录/轮询，回放数据从本地文件读 |
| `app.js` | 原版赛场脚本（保留作对照，**离线不加载**） |
| `scene.js` | 赛场 Three.js 渲染引擎（真正的 3D 棋盘绘制逻辑，`createBattleScene`） |
| `styles.css` / `favicon.svg` | 赛场静态样式 / 图标 |
| `vendor/three/` | Three.js r180（`three.module.js` + 它依赖的 `three.core.js` + `addons/controls/OrbitControls.js`） |
| `serve.py` | 本地静态服务器（仅标准库，绑 127.0.0.1；`.json.gz` 透明解压） |
| `replays/` | 放要观看的 replay（`.json` 或 `.json.gz`） |

> 注意：`three.module.js` 内部 `import ... from './three.core.js'`，**两个文件都要在**，缺一个整个页面 JS 就不执行（现象：一直卡在「正在加载 3D 战场」）。

## 2. 起 viewer

```bash
cd replay_viewer
python serve.py
# 打开 http://127.0.0.1:8765/offline.html
```

指定端口 / 直接打印某场回放的链接：

```bash
python serve.py --port 9000
python serve.py --replay "replays/20261217-053428_m_47fa1d7527e9_vs_教师小队.json.gz"
```

`Ctrl+C` 停止。服务器只监听 `127.0.0.1`，不对外暴露。

## 3. 放入要看的 replay

### 从服务器 `our_matches/` 取（推荐）

collector 已把含 714 / 714a 的对局单独导出到服务器：

```bash
~/tankgo/collector/our_matches/20261217-053428_m_47fa1d7527e9_vs_教师小队.json.gz
```

文件名格式：`开赛时间(UTC)_match_id_vs_对手.json.gz`，例如
`20261217-053428_m_47fa1d7527e9_vs_教师小队.json.gz`。

用 scp / paramiko 拷到本机 `replay_viewer/replays/` 后，浏览器打开：

```
http://127.0.0.1:8765/offline.html?replay=replays/20261217-053428_m_47fa1d7527e9_vs_教师小队.json.gz
```

中文文件名在浏览器地址栏会自动 URL-编码；也可直接打开 `http://127.0.0.1:8765/replays/` 目录点文件，再改 URL 参数。

### 不带参数

默认读 `replays/replay.json`；仓库里附了一场真实 714 对局作演示
（`replays/20261217-053428_m_47fa1d7527e9_vs_教师小队.json.gz`）。

支持两种格式：

- `.json`：`{"match": {...}, "frames": [...]}` 原文
- `.json.gz`：同样内容的 gzip 包（`serve.py` 自动加 `Content-Encoding: gzip`，浏览器透明解压，**不需要先解压**）

## 4. 操作

| 操作 | 方法 |
|---|---|
| 播放 / 暂停 | 回放控制条「暂停/播放」按钮，或 `Space` |
| 逐帧后退 / 前进 | `-1T` / `+1T` 按钮，或 `←` / `→`（会先暂停） |
| 跳到任意帧 | 拖动进度条 `replay-scrubber` |
| 倍速 | `1x` 按钮循环 `0.5x → 1x → 2x → 4x` |
| 复位 3D 视角 | 棋盘右下角圆形箭头按钮 |
| 战术叠层（射程 / 射界） | 左下「战术叠层: 射程/射界」按钮 |
| 退出回放 | 回放横幅上的「退出回放」 |

进度条上的小竖线是索引出来的事件标记：橙色 = 击毁，绿色 = 目标/占领。

## 5. 数据契约（扒 `app.js` 后的结论）

- `GET /api/matches/<id>/replay` → `{match, frames}`。
- `openReplay()` 取 `data.frames`，对每帧：
  - 用 `match.home_name / away_name / home_side / seed` 补进帧对象（`enrichedFrame`）；
  - 交给 `renderArenaFrame(enrichedFrame, {isReplay:true, paused:!playing, cumulativeEvents, ...})`；
  - `renderArenaFrame` 再调 `state.scene.update(arena, matchId, {paused})`，由 `scene.js` 的 Three.js 场景画 15×15 棋盘。
- 每帧字段（实测）：`tick / board_size / steel_walls / brick_walls / water_tiles / pickups / hazard_ring / tanks / shots / events / score / koth_ticks / koth_controller / base_capture / max_ticks / walls`（旧格式兼容）。
  - `tanks[]`：`id`（如 `"0-0"` = side-slot）、`side`（0=绿/1=橙）、`slot`、`tank_class`、`x/y`、`hp/max_hp`、`alive`、`facing`、`last_action`、`ammo/cooldown` 等。
  - `shots[]`：`shooter_id / target_id / side / damage / crit / blocked_by_guard / refunded` 等（有值时播放弹道与伤害飘字）。
  - `events[]`：`{tick, text}`，按 tick 累积显示；击毁/目标事件在进度条上打标记。
- `score[]` 按 **side** 索引；`match.home_side` 决定 home/away 分别对应哪一侧（**不是固定 home=绿**）。
- 回放播放间隔：`max(80, 400 / speed)` ms/帧。
- 离线补丁只改两处：`openReplay()` 里的数据来源 → `loadLocalReplay()` 读本地文件；`init()` 去掉 `fetchSession()` / `refreshAll()` / 轮询，改为按 URL 参数加载回放。渲染逻辑（`scene.js` + `renderArenaFrame` + 控制条）**原样复用**。

## 6. 常见坑

- **一直显示「正在加载 3D 战场」且没有棋盘**：JS 模块没跑起来。多半是 `vendor/three/three.core.js` 缺失，或浏览器太老不支持 importmap。按 F12 看 Network 有没有 404。
- **读取本地回放失败**：`?replay=` 路径要相对 `replay_viewer/` 根目录（例如 `replays/xxx.json.gz`），区分大小写。
- **WebGL 不可用**：`scene.js` 会显示「当前浏览器不支持 WebGL 3D 渲染」。换支持 WebGL 的浏览器 / 开启硬件加速。
- **文件名带中文打不开**：把文件名 URL-编码，或从 `http://127.0.0.1:8765/replays/` 目录页点进去拿编码后的 URL。

## 7. 合规

- 静态资源来自赛场公开站点；只做离线观看自己的对局。
- 全程不调用写接口（不传模型、不发对局、不打 ranked）。
- collector 侧只**新增导出**，不删/不改已有 DB 数据与 replay。
