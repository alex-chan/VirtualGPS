# VirtualGPS MVP

WiFi / Tailscale 下，电脑端 CLI 远程给 iPhone 注入模拟定位；iPhone 上的控制 App 选点选路线，发到电脑端，电脑端再注入回 iPhone（或注入到另一台 iPhone）。支持 iOS 26。

---

## 1. 技术栈

| 层 | 选型 | 原因 |
|---|---|---|
| 桌面 Daemon | Python 3.12 + `pymobiledevice3` | 唯一稳定跟进 iOS 17/18/26 协议（RemoteXPC tunnel + personalized DDI）的实现 |
| Web 框架 | FastAPI + `uvicorn` | async 原生，自带 WS 与 OpenAPI |
| 局域网发现 | `zeroconf` | 纯 Python，无系统依赖 |
| 二维码 | `qrcode`（终端 ANSI） | 配对时打印 |
| 打包 | Nuitka（首选）/ PyInstaller | 单文件可执行 |
| iOS App | SwiftUI + MapKit | 原生地图体验 |
| 跨网 | Tailscale | 用户安装官方 App，零配置 |

---

## 2. 核心设计原则

1. **不区分 LAN 与 Tailscale**——daemon 只是在 IP 上 listen，App 只是连 `host:port`，协议/鉴权/代码路径完全统一。
2. **一次配对，永久有效**——首配生成 `(token, cert_fingerprint)`，无论之后走 LAN 还是 Tailscale 都用同一份。
3. **多策略发现并行**——App 维护候选 endpoint 池：配对时记下的、mDNS 实时扫到的、MagicDNS 名、手输的，并行试连，最快可达者胜。
4. **Tunnel 与 Daemon 解耦**——`virtualgps tunnel` 是独立 sudo 子进程；`virtualgps daemon` 普通用户运行，通过 unix socket 找它要 RSD 地址。

---

## 3. 架构图

```
┌────────────────────────────────────────────────────────────────────────────┐
│  Mac (or Linux/Windows)                                                     │
│                                                                             │
│   sudo  virtualgps tunnel     ◄── unix socket ──   virtualgps daemon        │
│   ───────────────────────                          ────────────────         │
│   pymobiledevice3 tunneld                          FastAPI + WS (HTTPS)     │
│   (RemoteXPC tunnel, RSD)                          Route Engine (asyncio)   │
│           │                                        zeroconf 广播            │
│           │                                        Auth (token + TLS pin)   │
│           ▼                                                │                │
│      ┌─────────┐                                           │                │
│      │ iPhone  │                                           │                │
│      │ iOS 26  │ ◄── DvtSecureSocketProxy / LocationSim ───┘                │
│      └─────────┘                                                            │
└────────────────────────────────────────────────────────────────────────────┘
                                                            ▲
                                                            │  HTTPS / WSS
                                                            │  (LAN 或 Tailscale)
                                                            │
                                                  ┌─────────┴─────────┐
                                                  │  iOS Controller   │
                                                  │  SwiftUI + MapKit │
                                                  └───────────────────┘
```

控制 App 与被注入的 iPhone **可以是同一台**（最常见），也可以是不同设备。

---

## 4. CLI 表面

```bash
virtualgps tunnel  [--udid X]            # sudo, 维护 lockdown tunnel
virtualgps daemon  [--bind 0.0.0.0:8765]  # 普通用户, API + 发现
virtualgps pair                           # 终端二维码 + token
virtualgps devices                        # 列已配对 / 在线设备
virtualgps set <lat> <lon> [--udid X]     # 单点注入
virtualgps route <file.json> [--speed 1.4] [--loop]
virtualgps clear [--udid X]
virtualgps status [--watch]
virtualgps doctor                         # 自检：trust / tunnel / DDI / lib 版本
```

`pair` 输出示例：

```
Scan with VirtualGPS iOS:

   ▄▄▄▄▄▄▄ ▄▄ ▄▄▄ ▄ ▄▄▄▄▄▄▄
   █ ▄▄▄ █ ▀█▀▄▀█▀█ █ ▄▄▄ █
   ...

Endpoint primary :  https://mac-mini.tailxxxx.ts.net:8765
Endpoint LAN     :  https://192.168.1.42:8765
Token            :  vgps_7f3a...c2   (24h)
Cert SHA256      :  9a:2e:...:7c
```

---

## 5. HTTP / WS API

所有请求带 `Authorization: Bearer <token>`，TLS 自签 + App 端 pin 公钥指纹。

| 方法 | 路径 | 说明 |
|---|---|---|
| GET  | `/v1/ping`            | 健康检查（带 token 校验）|
| GET  | `/v1/devices`         | 已配对/在线 iPhone 列表 |
| POST | `/v1/location`        | `{udid, lat, lon, alt?, hAcc?}` 单点注入 |
| POST | `/v1/route/start`     | `{udid, points[], speedMps, mode, loop}` |
| POST | `/v1/route/pause`     | |
| POST | `/v1/route/resume`    | |
| POST | `/v1/route/stop`      | |
| POST | `/v1/clear`           | `{udid}` |
| GET  | `/v1/status`          | 当前每台设备状态快照 |
| WS   | `/v1/stream`          | 实时推 `{udid, lat, lon, idx, etaToNext}` |

配对接口（一次性，pair 流程内部用）：

| POST | `/v1/pair/claim` | App 用临时 PIN 换长期 token；同时拿到 cert 指纹 |

---

## 6. 路线文件格式（`route.json`）

```json
{
  "name": "morning walk",
  "mode": "walk",
  "loop": true,
  "speedMps": 1.4,
  "jitterMeters": 3,
  "points": [
    { "lat": 39.9042, "lon": 116.4074 },
    { "lat": 39.9050, "lon": 116.4080, "stayMs": 5000 },
    { "lat": 39.9061, "lon": 116.4093 }
  ]
}
```

引擎按 `speedMps` 与两点间大圆距离插值，1 Hz 推点，叠加 `jitterMeters` 内随机扰动。`stayMs` 为到点停留时长。

---

## 7. iOS App MVP 范围

- 配对：扫二维码，写入 Keychain（`endpoint, token, cert_fp`）
- 设备发现：并行 mDNS + MagicDNS + 已存 endpoint，取最先可达
- 设备列表：从 `/v1/devices` 拉，用户选要操控哪台 iPhone
- 选点：地图长按落 pin、POI 搜索、"用我当前真实位置"
- 单点：发 `/v1/location`
- 路线：waypoints + 速度档（步行/跑步/骑行/自定）+ 循环开关，发 `/v1/route/start`
- 实时反馈：`/v1/stream` WS，地图显示模拟位置游标
- 停止 / 清除按钮

不在 MVP 内：webhook、复杂规则、路线录制、多账户云同步。

---

## 8. iOS 26 关键工程点

1. **Tunnel 必须 root**——`virtualgps tunnel` 单独跑，普通 daemon 通过 unix socket 拿 RSD 地址。
2. **DDI personalization**——首次连接需联网，`pymobiledevice3` 自动从 Apple TSS 拿 image4 manifest，缓存到 `~/Library/Caches/pymobiledevice3/`。`doctor` 会预热。
3. **Trust 关系**——iPhone 第一次必须 USB 数据线与 Mac 建立信任；之后开"通过 WiFi 同步"即可纯无线。
4. **抗反作弊**：
   - `horizontalAccuracy` 默认 8m，可配
   - 每点 ±2m 高斯抖动
   - 路线模式按插值速度反推 `speed` 字段，不让其恒为 0
   - 给合理 `course` 值（按相邻点方位角）
5. **多设备**——每个 udid 独立 asyncio task，互不阻塞。
6. **断线恢复**——tunnel / lockdown 断开自动重建，daemon 不挂。

---

## 9. 仓库结构

```
VirtualGPS/
├── pyproject.toml
├── MVP.md                          ← 本文件
├── README.md
├── nuitka.config                   ← Nuitka 打包参数
├── src/virtualgps/
│   ├── __init__.py
│   ├── cli.py                      ← Typer / Click 入口
│   ├── config.py                   ← ~/.virtualgps/config.toml
│   ├── pairing.py                  ← QR / token / cert 生成
│   ├── auth.py                     ← FastAPI 依赖
│   ├── tls.py                      ← 自签证书生成 / 加载
│   ├── tunnel/
│   │   ├── runner.py               ← sudo helper, 启动 pymobiledevice3 tunneld
│   │   └── ipc.py                  ← unix socket 协议
│   ├── device/
│   │   ├── manager.py              ← 多设备注册 / 健康检查
│   │   ├── injector.py             ← LocationSimulation 封装
│   │   └── trust.py                ← lockdown trust check
│   ├── route/
│   │   ├── engine.py               ← asyncio 1Hz 插值 + 抖动
│   │   ├── geo.py                  ← 大圆距离 / 方位角
│   │   └── schema.py               ← pydantic 模型
│   ├── server/
│   │   ├── app.py                  ← FastAPI app
│   │   ├── routes.py               ← /v1/*
│   │   └── ws.py                   ← /v1/stream
│   └── discovery/
│       └── mdns.py                 ← zeroconf 广播
├── ios/                            ← 控制 App (SwiftUI)
│   ├── VirtualGPS.xcodeproj
│   └── VirtualGPS/
│       ├── App.swift
│       ├── Pairing/                ← QR 扫描
│       ├── Discovery/              ← 候选 endpoint 池
│       ├── API/                    ← 类型化客户端
│       ├── Map/                    ← MapKit 选点
│       └── Route/                  ← 路线编辑
└── tests/
    ├── test_route_engine.py
    ├── test_geo.py
    └── test_pairing.py
```

---

## 10. 落地里程碑

按风险从高到低排，每一步都能独立验证。

### M1 — 单点注入跑通（消除最大风险）
- 装 `pymobiledevice3`，USB 连一台 iOS 26 设备
- 写 `device/injector.py`，能 `set(lat, lon)` / `clear()`
- 写最小 `cli.py`：`virtualgps set <lat> <lon>`
- 在 iPhone 地图 App 看到位置变化即通过

### M2 — Tunnel 子进程化
- `virtualgps tunnel` 单独进程，需要 sudo
- unix socket IPC，daemon 拿 RSD 地址
- 验证 `virtualgps daemon` 不需要 root

### M3 — HTTPS API + 鉴权
- 自签证书生成 / 加载
- FastAPI 起 `/v1/ping` `/v1/location` `/v1/clear`
- token 中间件
- 本地 `curl --cacert ... -H "Authorization: ..."` 跑通

### M4 — Nuitka 单文件打包
- `virtualgps doctor` 在打包后能自检（lib 版本、trust、DDI 缓存）
- 一份产物在干净 Mac 上能直接跑

### M5 — 配对 + 二维码
- `virtualgps pair` 生成 PIN + 候选 endpoint 列表 + cert 指纹，打 QR
- `/v1/pair/claim` 用 PIN 换 token
- App 端先做命令行模拟器（`curl` 走完流程）

### M6 — mDNS 广播
- `zeroconf` 注册 `_virtualgps._tcp`，TXT 含 `udid_count`、`v=1`
- `dns-sd -B _virtualgps._tcp` 能看到

### M7 — 路线引擎
- `route/engine.py`：插值、速度、抖动、循环、暂停
- `/v1/route/start|pause|resume|stop`
- 单元测试覆盖 geo 计算

### M8 — iOS App MVP
- 扫码配对 → Keychain
- 候选 endpoint 池 + 并行可达性测试
- 设备列表 + 地图选点 + 单点发送
- WS 实时游标

### M9 — 路线编辑 UI
- waypoints + 速度档 + 循环
- 发送 `/v1/route/start`，地图实时游标

### M10 — Tailscale 验证
- 关 WiFi、走蜂窝 + Tailscale，确认 App 自动漂移到 MagicDNS endpoint
- 同 LAN 与跨网切换无感

---

## 11. M1 概念验证（约 50 行可跑代码）

```python
# proof_of_concept.py — 仅用于 M1 验证
import asyncio
import sys
from pymobiledevice3.usbmux import list_devices
from pymobiledevice3.remote.tunnel_service import (
    start_tunnel, get_core_device_tunnel_services,
)
from pymobiledevice3.services.dvt.dvt_secure_socket_proxy import DvtSecureSocketProxy
from pymobiledevice3.services.dvt.instruments.location_simulation import LocationSimulation


async def main(lat: float, lon: float):
    devices = list_devices()
    if not devices:
        sys.exit("no usb devices")
    udid = devices[0].serial
    print(f"using {udid}")

    # iOS 17+/26: 必须先建 lockdown tunnel
    async with start_tunnel(udid) as (rsd, _):
        async with DvtSecureSocketProxy.create_using_rsd(rsd) as dvt:
            LocationSimulation(dvt).set(lat, lon)
            print(f"location set to {lat}, {lon} — Ctrl+C to clear")
            try:
                await asyncio.Event().wait()
            except KeyboardInterrupt:
                LocationSimulation(dvt).clear()


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]), float(sys.argv[2])))
```

跑：

```bash
sudo python proof_of_concept.py 39.9042 116.4074
```

> 注：具体 import 路径以当前 `pymobiledevice3` 版本为准；`start_tunnel` 在不同小版本里位置略有调整，`virtualgps doctor` 应固化版本号。

---

## 12. 配置文件

`~/.virtualgps/config.toml`：

```toml
[server]
bind         = "0.0.0.0:8765"
cert_path    = "~/.virtualgps/cert.pem"
key_path     = "~/.virtualgps/key.pem"

[pairing]
token_ttl_h  = 720          # 30 天
pin_ttl_s    = 300          # 5 分钟

[location]
default_h_accuracy = 8.0
default_jitter_m   = 2.0

[devices]
# udid -> 别名（可选）
"00008130-001A2B3C4D5E6F70" = "my-iphone"
```

---

## 13. 安全模型一句话

> 不靠"在哪个网"判断信任。所有信任源自一次性配对生成的 `(token, cert_fingerprint)`。这两个值在 LAN、Tailscale、任意未来网络上等价有效；丢失或泄漏时通过 `virtualgps pair --revoke` 失效。

---

## 14. 不在 MVP 范围

- Web UI（CLI + iOS App 已覆盖核心）
- Windows / Linux 一等支持（先保 macOS，后做）
- 多用户 / 团队共享
- 路线录制（先支持手动编辑/导入）
- 反作弊更高级对抗（先做基础抖动/课程值）
- 自动从 Strava / GPX 导入（可加 `virtualgps import xxx.gpx`，但放后续）
