# Keil MAP Analyzer

一个面向嵌入式工程的 Keil `.map` 文件分析工具，支持命令行和 Windows 桌面 GUI。它可以快速查看 Flash/RAM 占用、scatter 区域占用、模块排行、符号排行、Stack/Heap 预留、阈值报警和可疑占用提示。

## 直接下载 Windows 程序

如果只是使用 GUI 工具，不需要安装 Python 环境，可以在 GitHub Releases 中下载已经打包好的 Windows 可执行程序：

[下载 Windows exe](https://github.com/worldpeaceful/KeilMapAnalyzer/releases)

下载后直接运行 `KeilMapAnalyzer-*.exe` 即可。源码仓库主要保存脚本和工程文件，Windows exe 建议通过 Releases 发布和下载。

## 软件截图

![Keil MAP Analyzer GUI](docs/images/gui-overview.png)

## 功能特性

- 递归扫描目录中的 `.map` 文件
- 支持 Keil ARMCC/ARMClang 常见 map 汇总格式
- 解析 `Code`、`RO-data`、`RW-data`、`ZI-data`
- 估算 `Flash = Code + RO-data + RW-data`
- 估算 `RAM = RW-data + ZI-data`
- 读取同名或工程附近 `.sct` scatter 文件，显示区域占用
- 自动识别 STM32 / GD32 芯片型号
- 优先从 Keil `.uvprojx/.uvproj` 的 `<Device>` 读取精确型号
- 显示模块排行和符号排行，支持搜索、排序、双击详情
- 分析 Stack/Heap 静态预留
- 支持 Flash/RAM 阈值报警
- 提示可疑占用：大数组、大函数、数学库、printf/scanf、HAL 大模块等
- 记录最近打开的 map 或工程目录
- 支持 PyInstaller 打包成单文件 Windows exe

## 项目结构

```text
.
├─ analyze_keil_map.py      # CLI 和核心 map 解析逻辑
├─ keil_map_gui.py          # PySide6 Windows GUI
├─ requirements.txt         # GUI/打包依赖
├─ run_gui.bat              # 本地启动 GUI
├─ build_exe.bat            # PyInstaller 打包脚本
├─ build_exe_nuitka.bat     # Nuitka 打包脚本，实验性
├─ README.md
├─ CHANGELOG.md
├─ CONTRIBUTING.md
├─ LICENSE
├─ docs/
│  └─ BUILDING.md
└─ examples/
   └─ README.md
```

## 环境要求

- Windows 10/11
- Python 3.10+
- Keil 生成的 `.map` 文件

命令行分析只使用 Python 标准库。GUI 需要 PySide6。

## 安装依赖

```powershell
python -m pip install -r requirements.txt
```

## 命令行使用

分析单个 map 文件：

```powershell
python analyze_keil_map.py "C:\path\to\project.map"
```

递归分析目录：

```powershell
python analyze_keil_map.py "C:\path\to\KeilProject"
```

控制模块/符号排行数量：

```powershell
python analyze_keil_map.py "C:\path\to\KeilProject" --top 20
```

## GUI 使用

安装依赖后运行：

```powershell
python keil_map_gui.py
```

也可以双击：

```text
run_gui.bat
```

GUI 支持：

- 选择 `.map` 文件
- 选择工程目录并递归扫描
- 查看 Flash/RAM 进度条
- 查看 scatter 区域占用
- 查看 Stack/Heap
- 搜索模块和符号
- 双击模块/符号查看详情
- 设置 Flash/RAM 阈值
- 查看提示/报警
- 最近打开记录

## 打包 Windows exe

推荐使用 PyInstaller：

```powershell
build_exe.bat
```

输出位置：

```text
dist\KeilMapAnalyzer.exe
```

如果 exe 正在运行，Windows 会锁定文件，打包时可能无法覆盖。请先关闭正在运行的程序，或改用新的输出名称。

## 重要说明

- `STACK` / `HEAP` 显示的是链接时静态预留大小，不是运行时实际峰值。
- 阈值报警和可疑占用提示是静态分析建议，不等同于运行时诊断。
- `.map`、`.sct`、Keil 工程文件可能包含项目或客户信息，开源前请确认已经脱敏。
- 当前主要面向 Keil ARMCC/ARMClang map。GCC map 不是主要支持目标。

## 许可证

本项目使用 [MIT License](LICENSE)。
