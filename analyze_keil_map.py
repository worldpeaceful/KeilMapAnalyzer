#!/usr/bin/env python3
"""Find and summarize Keil MAP files.

First-pass parser for Keil ARMCC/ARMClang output. It focuses on the stable
"Program Size" summary line:

    Program Size: Code=1234 RO-data=56 RW-data=78 ZI-data=90

Estimated Flash usage is Code + RO-data + RW-data.
Estimated RAM usage is RW-data + ZI-data.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path


PROGRAM_SIZE_RE = re.compile(
    r"Program\s+Size\s*:\s*"
    r"Code\s*=\s*(?P<code>[\d,]+)\s*"
    r"RO-?data\s*=\s*(?P<ro_data>[\d,]+)\s*"
    r"RW-?data\s*=\s*(?P<rw_data>[\d,]+)\s*"
    r"ZI-?data\s*=\s*(?P<zi_data>[\d,]+)",
    re.IGNORECASE,
)

GRAND_TOTALS_RE = re.compile(
    r"^\s*"
    r"(?P<code>[\d,]+)\s+"
    r"(?P<inc_data>[\d,]+)\s+"
    r"(?P<ro_data>[\d,]+)\s+"
    r"(?P<rw_data>[\d,]+)\s+"
    r"(?P<zi_data>[\d,]+)\s+"
    r"(?P<debug>[\d,]+)\s+"
    r"Grand\s+Totals\s*$",
    re.IGNORECASE | re.MULTILINE,
)

REGION_RE = re.compile(
    r"(?P<kind>Load|Execution)\s+Region\s+"
    r"(?P<name>\S+)\s+"
    r"\((?:Base|Exec base):\s*0x(?P<base>[0-9a-fA-F]+),"
    r"[^)]*?Size:\s*0x(?P<used>[0-9a-fA-F]+),\s*"
    r"Max:\s*0x(?P<max>[0-9a-fA-F]+)",
    re.IGNORECASE | re.DOTALL,
)

SCT_REGION_RE = re.compile(
    r"^\s*"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_$]*)\s+"
    r"(?P<base>0x[0-9a-fA-F]+|\d+)\s+"
    r"(?P<size>0x[0-9a-fA-F]+|\d+)"
    r"(?P<attrs>[^{};]*)\{",
    re.MULTILINE,
)

MCU_PART_RE = re.compile(
    r"(?<![A-Z0-9])(?:STM32|GD32)[A-Z0-9]{4,12}(?![A-Z0-9])",
    re.IGNORECASE,
)

KEIL_DEVICE_RE = re.compile(
    r"<Device>\s*(?P<device>[^<\s]+)\s*</Device>",
    re.IGNORECASE,
)

COMPONENT_ROW_RE = re.compile(
    r"^\s*"
    r"(?P<code>[\d,]+)\s+"
    r"(?P<inc_data>[\d,]+)\s+"
    r"(?P<ro_data>[\d,]+)\s+"
    r"(?P<rw_data>[\d,]+)\s+"
    r"(?P<zi_data>[\d,]+)\s+"
    r"(?P<debug>[\d,]+)\s+"
    r"(?P<name>\S.*?)\s*$",
    re.MULTILINE,
)

SYMBOL_ROW_RE = re.compile(
    r"^\s*"
    r"(?P<name>\S+)\s+"
    r"0x(?P<address>[0-9a-fA-F]+)\s+"
    r"(?P<type>.+?)\s+"
    r"(?P<size>[\d,]+)\s+"
    r"(?P<object>.+?\([^)]*\))\s*$",
    re.MULTILINE,
)

REMOVED_RESERVE_RE = re.compile(
    r"Removing\s+(?P<object>\S+\((?P<name>HEAP|STACK)\)),\s+\((?P<size>[\d,]+)\s+bytes\)\.",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ProgramSize:
    code: int
    ro_data: int
    rw_data: int
    zi_data: int

    @property
    def flash(self) -> int:
        return self.code + self.ro_data + self.rw_data

    @property
    def ram(self) -> int:
        return self.rw_data + self.zi_data


@dataclass(frozen=True)
class MemoryCapacity:
    flash: int | None = None
    ram: int | None = None
    source: str = "not found"


@dataclass(frozen=True)
class RegionInfo:
    name: str
    kind: str
    base: int
    max_size: int
    used_size: int | None = None
    source: str = "map"


@dataclass(frozen=True)
class ModuleSize:
    name: str
    code: int
    ro_data: int
    rw_data: int
    zi_data: int
    debug: int
    category: str

    @property
    def flash(self) -> int:
        return self.code + self.ro_data + self.rw_data

    @property
    def ram(self) -> int:
        return self.rw_data + self.zi_data

    @property
    def total(self) -> int:
        return self.code + self.ro_data + self.rw_data + self.zi_data


@dataclass(frozen=True)
class SymbolSize:
    name: str
    address: int
    symbol_type: str
    size: int
    object_section: str


@dataclass(frozen=True)
class StackHeapInfo:
    name: str
    size: int
    address: int | None
    object_name: str
    status: str


@dataclass(frozen=True)
class MapSummary:
    path: Path
    program_size: ProgramSize | None
    capacity: MemoryCapacity
    regions: list[RegionInfo]
    scatter_path: Path | None
    modules: list[ModuleSize]
    symbols: list[SymbolSize]
    stack_heap: list[StackHeapInfo]
    chip: str | None


def parse_size(value: str) -> int:
    return int(value.replace(",", ""))


def parse_hex_size(value: str) -> int:
    return int(value, 16)


def parse_int(value: str) -> int:
    return int(value, 16) if value.lower().startswith("0x") else int(value)


def find_map_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root] if root.suffix.lower() == ".map" else []

    return sorted(path for path in root.rglob("*.map") if path.is_file())


def parse_program_size(text: str) -> ProgramSize | None:
    match = PROGRAM_SIZE_RE.search(text)
    if match:
        return ProgramSize(
            code=parse_size(match.group("code")),
            ro_data=parse_size(match.group("ro_data")),
            rw_data=parse_size(match.group("rw_data")),
            zi_data=parse_size(match.group("zi_data")),
        )

    match = GRAND_TOTALS_RE.search(text)
    if match:
        return ProgramSize(
            code=parse_size(match.group("code")),
            ro_data=parse_size(match.group("ro_data")),
            rw_data=parse_size(match.group("rw_data")),
            zi_data=parse_size(match.group("zi_data")),
        )

    return None


def infer_scatter_region_kind(name: str, attrs: str) -> str:
    upper_name = name.upper()
    upper_attrs = attrs.upper()

    if upper_name.startswith("LR_") or "LOAD" in upper_attrs:
        return "Load"

    return "Execution"


def parse_scatter_regions(text: str) -> list[RegionInfo]:
    regions: list[RegionInfo] = []

    for match in SCT_REGION_RE.finditer(text):
        name = match.group("name")
        regions.append(
            RegionInfo(
                name=name,
                kind=infer_scatter_region_kind(name, match.group("attrs")),
                base=parse_int(match.group("base")),
                max_size=parse_int(match.group("size")),
                source="scatter",
            )
        )

    return regions


def parse_component_category(name: str) -> str | None:
    lower_name = name.lower()

    if "total" in lower_name or name.startswith("("):
        return None

    if lower_name.endswith(".o"):
        return "object"

    if lower_name.endswith(".l"):
        return "library"

    if ".l(" in lower_name and lower_name.endswith(".o)"):
        return "library member"

    return None


def parse_modules(text: str) -> list[ModuleSize]:
    modules: list[ModuleSize] = []

    for match in COMPONENT_ROW_RE.finditer(text):
        name = match.group("name")
        category = parse_component_category(name)
        if category is None:
            continue

        modules.append(
            ModuleSize(
                name=name,
                code=parse_size(match.group("code")),
                ro_data=parse_size(match.group("ro_data")),
                rw_data=parse_size(match.group("rw_data")),
                zi_data=parse_size(match.group("zi_data")),
                debug=parse_size(match.group("debug")),
                category=category,
            )
        )

    return sorted(modules, key=lambda module: module.total, reverse=True)


def parse_symbols(text: str) -> list[SymbolSize]:
    symbols: list[SymbolSize] = []
    symbol_start = text.find("Local Symbols")
    symbol_end = text.find("Memory Map of the image", symbol_start)
    symbol_text = text

    if symbol_start != -1:
        symbol_text = text[symbol_start : symbol_end if symbol_end != -1 else len(text)]

    for match in SYMBOL_ROW_RE.finditer(symbol_text):
        size = parse_size(match.group("size"))
        if size <= 0:
            continue

        symbol_type = " ".join(match.group("type").split())
        if symbol_type.lower() in {"section", "number"}:
            continue

        symbols.append(
            SymbolSize(
                name=match.group("name"),
                address=parse_hex_size(match.group("address")),
                symbol_type=symbol_type,
                size=size,
                object_section=match.group("object"),
            )
        )

    return sorted(symbols, key=lambda symbol: symbol.size, reverse=True)


def parse_stack_heap(text: str) -> list[StackHeapInfo]:
    items: list[StackHeapInfo] = []
    seen: set[tuple[str, str, int]] = set()

    for line in text.splitlines():
        parts = line.split()
        if len(parts) < 7:
            continue

        if not parts[0].lower().startswith("0x") or not parts[2].lower().startswith("0x"):
            continue

        section_index = 6
        if parts[section_index] == "*" and len(parts) > section_index + 1:
            section_index += 1

        section_name = parts[section_index]
        section_upper = section_name.upper()
        if "STACK" not in section_upper and "HEAP" not in section_upper:
            continue

        object_name = parts[section_index + 1] if len(parts) > section_index + 1 else ""
        item = StackHeapInfo(
            name=section_name,
            size=parse_hex_size(parts[2][2:]),
            address=parse_hex_size(parts[0][2:]),
            object_name=object_name,
            status="linked",
        )
        key = (item.name.upper(), item.object_name, item.size)
        if key not in seen:
            seen.add(key)
            items.append(item)

    for match in REMOVED_RESERVE_RE.finditer(text):
        item = StackHeapInfo(
            name=match.group("name").upper(),
            size=parse_size(match.group("size")),
            address=None,
            object_name=match.group("object"),
            status="removed",
        )
        key = (item.name.upper(), item.object_name, item.size)
        if key not in seen:
            seen.add(key)
            items.append(item)

    return sorted(items, key=lambda item: (item.status != "linked", item.name))


def parse_map_regions(text: str) -> list[RegionInfo]:
    regions: list[RegionInfo] = []

    for match in REGION_RE.finditer(text):
        regions.append(
            RegionInfo(
                name=match.group("name"),
                kind=match.group("kind").title(),
                base=parse_hex_size(match.group("base")),
                max_size=parse_hex_size(match.group("max")),
                used_size=parse_hex_size(match.group("used")),
                source="map",
            )
        )

    return regions


def find_scatter_file(map_path: Path) -> Path | None:
    same_stem = map_path.with_suffix(".sct")
    if same_stem.exists():
        return same_stem

    same_dir = sorted(map_path.parent.glob("*.sct"))
    if len(same_dir) == 1:
        return same_dir[0]

    return None


def merge_region_usage(map_regions: list[RegionInfo], scatter_regions: list[RegionInfo]) -> list[RegionInfo]:
    map_by_name = {region.name.upper(): region for region in map_regions}
    merged: list[RegionInfo] = []
    seen: set[str] = set()

    for scatter_region in scatter_regions:
        key = scatter_region.name.upper()
        map_region = map_by_name.get(key)
        seen.add(key)

        merged.append(
            RegionInfo(
                name=scatter_region.name,
                kind=map_region.kind if map_region else scatter_region.kind,
                base=scatter_region.base,
                max_size=scatter_region.max_size,
                used_size=map_region.used_size if map_region else None,
                source="scatter+map" if map_region else "scatter",
            )
        )

    for map_region in map_regions:
        if map_region.name.upper() not in seen:
            merged.append(map_region)

    return merged


def classify_region(name: str, kind: str) -> str | None:
    upper_name = name.upper()
    upper_kind = kind.upper()

    if upper_kind == "LOAD" and any(token in upper_name for token in ("IROM", "ROM", "FLASH")):
        return "flash"

    if upper_kind == "EXECUTION" and any(token in upper_name for token in ("IRAM", "RAM", "SRAM")):
        return "ram"

    return None


def parse_memory_capacity(text: str) -> MemoryCapacity:
    flash: int | None = None
    ram: int | None = None

    for match in REGION_RE.finditer(text):
        region_type = classify_region(match.group("name"), match.group("kind"))
        if region_type is None:
            continue

        max_size = parse_hex_size(match.group("max"))
        if max_size == 0:
            continue

        if region_type == "flash":
            flash = max_size if flash is None else max(flash, max_size)
        elif region_type == "ram":
            ram = max_size if ram is None else max(ram, max_size)

    source = "Keil region Max" if flash is not None or ram is not None else "not found"
    return MemoryCapacity(flash=flash, ram=ram, source=source)


def capacity_from_regions(regions: list[RegionInfo]) -> MemoryCapacity:
    flash: int | None = None
    ram: int | None = None

    for region in regions:
        region_type = classify_region(region.name, region.kind)
        if region_type == "flash":
            flash = region.max_size if flash is None else max(flash, region.max_size)
        elif region_type == "ram":
            ram = region.max_size if ram is None else max(ram, region.max_size)

    source = "scatter file" if flash is not None or ram is not None else "not found"
    return MemoryCapacity(flash=flash, ram=ram, source=source)


def detect_chip(path: Path, text: str) -> str | None:
    project_device = detect_chip_from_keil_project(path)
    if project_device:
        return project_device

    candidates = MCU_PART_RE.findall(f"{path} {text[:8192]}")
    if not candidates:
        return None

    return candidates[0].upper()


def detect_chip_from_keil_project(map_path: Path) -> str | None:
    search_dirs = [map_path.parent, *list(map_path.parents)[:5]]
    for directory in search_dirs:
        for pattern in ("*.uvprojx", "*.uvproj"):
            for project_path in sorted(directory.glob(pattern)):
                try:
                    project_text = read_text(project_path)
                except OSError:
                    continue

                match = KEIL_DEVICE_RE.search(project_text)
                if match:
                    return match.group("device").upper()

    return None


def read_text(path: Path) -> str:
    for encoding in ("utf-8", "gbk", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue

    return path.read_text(encoding="latin-1", errors="replace")


def analyze_map(path: Path) -> MapSummary:
    text = read_text(path)
    map_regions = parse_map_regions(text)
    scatter_path = find_scatter_file(path)
    scatter_regions = parse_scatter_regions(read_text(scatter_path)) if scatter_path else []
    regions = merge_region_usage(map_regions, scatter_regions) if scatter_regions else map_regions
    capacity = capacity_from_regions(scatter_regions) if scatter_regions else parse_memory_capacity(text)

    return MapSummary(
        path=path,
        program_size=parse_program_size(text),
        capacity=capacity,
        regions=regions,
        scatter_path=scatter_path,
        modules=parse_modules(text),
        symbols=parse_symbols(text),
        stack_heap=parse_stack_heap(text),
        chip=detect_chip(path, text),
    )


def format_bytes(value: int) -> str:
    kib = value / 1024
    return f"{value:>10,d} bytes ({kib:>8.2f} KiB)"


def format_usage(used: int, total: int | None) -> str:
    if total is None:
        return format_bytes(used)

    percent = used / total * 100 if total else 0
    return f"{format_bytes(used)} / {format_bytes(total)}  {percent:>6.2f}%"


def format_source(source: str) -> str:
    labels = {
        "scatter file": ".sct scatter 文件",
        "Keil region Max": "Keil map 区域 Max",
        "not found": "未识别到容量来源",
    }
    return labels.get(source, source)


def format_region_kind(kind: str) -> str:
    labels = {
        "Load": "Load/装载",
        "Execution": "Exec/执行",
    }
    return labels.get(kind, kind)


def format_hex(value: int) -> str:
    return f"0x{value:08X}"


def truncate(value: str, width: int) -> str:
    if len(value) <= width:
        return value

    if width <= 3:
        return value[:width]

    return value[: width - 3] + "..."


def print_module_ranking(summary: MapSummary, top_count: int) -> None:
    if top_count <= 0 or not summary.modules:
        return

    print(f"  模块排行 Top Modules（按 Code+RO+RW+ZI，总量前 {min(top_count, len(summary.modules))} 项）:")
    print("    说明: Flash列=Code+RO+RW，RAM列=RW+ZI，用于快速定位占用较大的 .o/.lib 模块。")
    print("    Total      Flash        RAM      Code        RO        RW        ZI   模块名 Name")
    for module in summary.modules[:top_count]:
        print(
            "    "
            f"{module.total:>6,d} "
            f"{module.flash:>10,d} "
            f"{module.ram:>10,d} "
            f"{module.code:>9,d} "
            f"{module.ro_data:>9,d} "
            f"{module.rw_data:>9,d} "
            f"{module.zi_data:>9,d}   "
            f"{module.name}"
        )


def print_symbol_ranking(summary: MapSummary, top_count: int) -> None:
    if top_count <= 0 or not summary.symbols:
        return

    print(f"  符号排行 Top Symbols（函数/变量按大小，前 {min(top_count, len(summary.symbols))} 项）:")
    print("    说明: 这里适合查大函数、大数组、大缓冲区；Section/Number 汇总项已过滤。")
    print("    Size       Address      Type        符号名 Name                    Object(Section)")
    for symbol in summary.symbols[:top_count]:
        print(
            "    "
            f"{symbol.size:>6,d}   "
            f"{format_hex(symbol.address)}   "
            f"{truncate(symbol.symbol_type, 10):<10}  "
            f"{truncate(symbol.name, 28):<28}  "
            f"{symbol.object_section}"
        )


def print_stack_heap(summary: MapSummary) -> None:
    if not summary.stack_heap:
        print("  堆栈分析 Stack/Heap: 未在 map 中找到 STACK/HEAP 区域。")
        return

    linked_items = [item for item in summary.stack_heap if item.status == "linked"]
    linked_total = sum(item.size for item in linked_items)

    print("  堆栈分析 Stack/Heap:")
    print("    说明: 已链接的 STACK/HEAP 会占用 RAM；被 Removing 的项表示链接器最终未放入镜像。")
    for item in summary.stack_heap:
        label = "已链接" if item.status == "linked" else "已移除"
        if item.address is None:
            location = "地址: -"
        else:
            location = f"地址: {format_hex(item.address)}~{format_hex(item.address + item.size)}"

        usage = format_usage(item.size, summary.capacity.ram) if item.status == "linked" else format_bytes(item.size)
        print(f"    {item.name:<10} {label:<6} {location:<31} 大小: {usage}  来源: {item.object_name}")

    if linked_items:
        print(f"    已链接堆栈合计: {format_usage(linked_total, summary.capacity.ram)}")


def print_region_usage(summary: MapSummary) -> None:
    if not summary.regions:
        return

    if summary.scatter_path:
        print(f"  Scatter 文件: {summary.scatter_path}")

    print("  区域占用 Region Usage（容量来自 .sct，实际占用来自 .map）:")
    for region in summary.regions:
        used = region.used_size
        usage = "未链接/未使用" if used is None else format_usage(used, region.max_size)
        print(f"    {region.name:<12} {format_region_kind(region.kind):<13} Base {format_hex(region.base)}  {usage}")


def print_summary(summary: MapSummary, top_count: int) -> None:
    print(f"Map 文件: {summary.path}")
    if summary.chip:
        print(f"  芯片型号: {summary.chip}")

    size = summary.program_size
    if size is None:
        print("  程序大小: 未找到 Program Size / Grand Totals 汇总")
        if summary.capacity.flash is not None or summary.capacity.ram is not None:
            print(f"  容量来源: {format_source(summary.capacity.source)}")
            if summary.capacity.flash is not None:
                print(f"    Flash: {format_bytes(summary.capacity.flash)}")
            if summary.capacity.ram is not None:
                print(f"    RAM:   {format_bytes(summary.capacity.ram)}")
        print_region_usage(summary)
        print_stack_heap(summary)
        print_module_ranking(summary, top_count)
        print_symbol_ranking(summary, top_count)
        print()
        return

    print("  核心占用 Summary:")
    print(f"    Code:    {format_bytes(size.code)}  程序代码")
    print(f"    RO-data: {format_bytes(size.ro_data)}  只读常量")
    print(f"    RW-data: {format_bytes(size.rw_data)}  已初始化的可读写数据")
    print(f"    ZI-data: {format_bytes(size.zi_data)}  零初始化数据，例如 bss")
    print(f"  总体估算 Estimated（容量来源: {format_source(summary.capacity.source)}）:")
    print("    说明: Flash = Code + RO-data + RW-data；RAM = RW-data + ZI-data。")
    print(f"    Flash:   {format_usage(size.flash, summary.capacity.flash)}")
    print(f"    RAM:     {format_usage(size.ram, summary.capacity.ram)}")
    print_region_usage(summary)
    print_stack_heap(summary)
    print_module_ranking(summary, top_count)
    print_symbol_ranking(summary, top_count)
    print()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="查找 Keil .map 文件，并分析 Flash/RAM、scatter 区域、模块排行和符号排行。"
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=".",
        help="要递归搜索的目录，或单个 .map 文件。默认: 当前目录。",
    )
    parser.add_argument(
        "--top",
        type=int,
        default=10,
        help="模块和符号排行显示数量。设为 0 可隐藏排行。默认: 10。",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.path).expanduser().resolve()

    if not root.exists():
        print(f"路径不存在: {root}", file=sys.stderr)
        return 2

    map_files = find_map_files(root)
    if not map_files:
        print(f"未找到 .map 文件: {root}", file=sys.stderr)
        return 1

    summaries = [analyze_map(path) for path in map_files]
    for summary in summaries:
        print_summary(summary, args.top)

    missing = sum(1 for summary in summaries if summary.program_size is None)
    if missing:
        print(f"警告: {missing} 个 map 文件未找到 Keil Program Size / Grand Totals 汇总。", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
