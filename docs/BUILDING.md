# Building

本文档说明如何从源码运行和打包 Keil MAP Analyzer。

## 运行 GUI

```powershell
python -m pip install -r requirements.txt
python keil_map_gui.py
```

或双击：

```text
run_gui.bat
```

## 使用 PyInstaller 打包

```powershell
build_exe.bat
```

等价命令：

```powershell
python -m PyInstaller --noconfirm --clean --windowed --onefile --name KeilMapAnalyzer keil_map_gui.py
```

输出：

```text
dist\KeilMapAnalyzer.exe
```

## 使用 Nuitka 打包

Nuitka 版本作为实验性方案保留：

```powershell
build_exe_nuitka.bat
```

如果遇到 Qt 插件、杀毒误报或启动失败，优先使用 PyInstaller 版本。

## 常见问题

### PermissionError: 拒绝访问 dist\KeilMapAnalyzer.exe

通常是 exe 正在运行，Windows 锁定了文件。关闭程序后重新打包即可。

### 深色模式下控件颜色异常

GUI 已强制使用 Qt Fusion 浅色调色板。如果仍出现显示异常，请提交截图、Windows 版本和缩放比例。

### 没有 Python 的电脑能不能运行

PyInstaller `--onefile` 打包出的 exe 已包含 Python 运行时和依赖。目标电脑不需要安装 Python。
