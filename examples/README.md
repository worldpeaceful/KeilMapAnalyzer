# Examples

这里用于放置脱敏后的 `.map` / `.sct` 示例文件。

真实 Keil map 文件可能包含：

- 用户名和本机绝对路径
- 产品名、客户名、公司名
- 源文件结构
- 函数名和变量名
- 第三方库信息

提交示例前请先脱敏。默认 `.gitignore` 会忽略 `*.map` 和 `*.sct`，如果确实要提交公开样本，请使用：

```powershell
git add -f examples\sample.map examples\sample.sct
```

建议示例越小越好，只保留能复现解析问题的关键片段。
