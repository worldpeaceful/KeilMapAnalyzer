# Contributing

欢迎提交 issue、功能建议和 pull request。

## 本地开发

```powershell
python -m pip install -r requirements.txt
python -m py_compile analyze_keil_map.py keil_map_gui.py
python analyze_keil_map.py --help
python keil_map_gui.py
```

## 提交前检查

请至少运行：

```powershell
python -m py_compile analyze_keil_map.py keil_map_gui.py
python analyze_keil_map.py --help
```

如果修改了 GUI 或打包逻辑，也建议运行：

```powershell
build_exe.bat
```

## 提交 map 样本

真实 `.map`、`.sct`、Keil 工程文件可能包含客户、产品、路径或源码信息。提交样本前请先脱敏。

建议：

- 删除真实公司名、产品名、用户名和绝对路径
- 删除不必要的源码路径
- 使用最小化样本复现问题
- 在 issue 中说明工具链版本和 Keil 版本

## 代码风格

- 优先保持标准库实现，除 GUI 外避免不必要依赖
- 解析逻辑尽量放在 `analyze_keil_map.py`
- GUI 逻辑放在 `keil_map_gui.py`
- 新增 map 格式支持时，请尽量提供脱敏样本或关键片段
