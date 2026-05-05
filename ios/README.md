# VirtualGPS iOS App (MVP)

SwiftUI 控制器：扫码配对 → 选 iPhone → 地图选点 → 注入。

## 快速运行

```bash
brew install xcodegen          # 一次性
cd ios
./make_project.sh              # 生成 VirtualGPS.xcodeproj
```

之后两条路任选：

### A. Xcode GUI（推荐用于真机调试）

```bash
open VirtualGPS.xcodeproj
```

- 选 target `VirtualGPS` → Signing & Capabilities → 选你的 Team（个人 Apple ID 也行）
- 选 iPhone 真机或 Simulator 跑

### B. 命令行（适合 Simulator 快速迭代）

```bash
open -a Simulator              # 启动一个模拟器（任意机型，如 iPhone 16）
./build_sim.sh                 # 编译 + 安装 + 启动
# 或指定机型：
DEVICE="iPhone 15 Pro" ./build_sim.sh
```

> Simulator 没相机，扫不了码 —— 在配对页用底部 "Paste link instead"
> 把 `virtualgps://pair?d=...` 直接粘进去就行。

## 配对端到端

1. **Mac**：`sudo .venv/bin/virtualgps daemon`
2. **Mac 另一终端**：`.venv/bin/virtualgps pair`
   - 真机：用 iPhone 摄像头对着终端 QR 扫
   - 模拟器：把 `virtualgps://pair?d=...` 那行 AirDrop / 复制到剪贴板，App 里粘贴
3. **iPhone**（被注入的设备）：必须先用 USB 线 trust 过这台 Mac、开 Developer Mode、装好 App
4. App 会自动列出 daemon 已挂的 iPhone；选好 → 地图点一下 → Send

## 文件

```
ios/
├── README.md
├── project.yml             ← XcodeGen 配置（项目唯一来源）
├── make_project.sh         ← 生成 .xcodeproj
├── build_sim.sh            ← 一键 build + 装 + 启动到 Simulator
└── Sources/
    ├── VirtualGPSApp.swift
    ├── Pairing.swift
    ├── APIClient.swift
    ├── Discovery.swift
    ├── QRScannerView.swift
    ├── PairingView.swift
    └── MainView.swift
```

`VirtualGPS.xcodeproj` 由 `make_project.sh` 生成，不入 git
（已在根 `.gitignore` 里加规则即可）。
