#!/usr/bin/env python3
"""Windows desktop GUI for Keil MAP analysis."""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PySide6.QtCore import QSettings, Qt
    from PySide6.QtGui import QColor, QPalette
    from PySide6.QtWidgets import (
        QApplication,
        QFileDialog,
        QFrame,
        QGridLayout,
        QGroupBox,
        QHBoxLayout,
        QHeaderView,
        QLabel,
        QLineEdit,
        QListWidget,
        QListWidgetItem,
        QMainWindow,
        QMenu,
        QMessageBox,
        QPushButton,
        QProgressBar,
        QSpinBox,
        QSplitter,
        QSizePolicy,
        QTabWidget,
        QTableWidget,
        QTableWidgetItem,
        QToolButton,
        QVBoxLayout,
        QWidget,
    )
except ImportError as exc:  # pragma: no cover - only used before dependency install.
    raise SystemExit(
        "缺少 PySide6 依赖。请先执行: pip install -r requirements.txt"
    ) from exc

from analyze_keil_map import MapSummary, analyze_map, find_map_files, format_bytes, format_source


APP_STYLE = """
QMainWindow {
    background: #f4f6f8;
}
QWidget {
    font-family: "Microsoft YaHei", "Segoe UI", Arial;
    font-size: 10pt;
    color: #1f2933;
}
QGroupBox {
    border: 1px solid #c9d3dd;
    border-radius: 6px;
    margin-top: 12px;
    padding: 12px 8px 8px 8px;
    background: #ffffff;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #334e68;
    font-weight: 600;
}
QPushButton {
    background: #1f6feb;
    color: white;
    border: 0;
    border-radius: 5px;
    padding: 7px 12px;
    font-weight: 600;
}
QPushButton:hover {
    background: #1158c7;
}
QPushButton:pressed {
    background: #0d419d;
}
QPushButton#secondaryButton {
    background: #5f6f7f;
}
QPushButton#secondaryButton:hover {
    background: #4b5968;
}
QLineEdit, QSpinBox {
    background: white;
    border: 1px solid #b9c5d1;
    border-radius: 5px;
    padding: 6px;
}
QSpinBox {
    min-height: 32px;
    min-width: 72px;
}
QToolButton#rankArrowButton {
    background: #eef2f6;
    color: #243b53;
    border: 1px solid #b9c5d1;
    border-radius: 4px;
    padding: 0;
    font-size: 9pt;
    font-weight: 700;
}
QToolButton#rankArrowButton:hover {
    background: #dbe5ee;
}
QToolButton#rankArrowButton:pressed {
    background: #cbd8e4;
}
QListWidget, QTableWidget {
    background: white;
    border: 1px solid #c9d3dd;
    border-radius: 5px;
    gridline-color: #e4e9ee;
}
QHeaderView::section {
    background: #e9eef4;
    color: #243b53;
    border: 0;
    border-right: 1px solid #d5dde5;
    padding: 6px;
    font-weight: 600;
}
QProgressBar {
    border: 1px solid #b9c5d1;
    border-radius: 5px;
    background: #eef2f6;
    height: 18px;
    text-align: center;
}
QProgressBar::chunk {
    background: #2f9e44;
    border-radius: 4px;
}
QTabWidget::pane {
    border: 1px solid #c9d3dd;
    border-radius: 5px;
    background: #ffffff;
    top: -1px;
}
QTabBar::tab {
    background: #edf2f7;
    color: #243b53;
    border: 1px solid #c9d3dd;
    border-bottom: 0;
    border-top-left-radius: 5px;
    border-top-right-radius: 5px;
    padding: 7px 16px;
    margin-right: 2px;
}
QTabBar::tab:selected {
    background: #ffffff;
    color: #102a43;
    font-weight: 600;
}
QTabBar::tab:hover {
    background: #e2e8f0;
    color: #102a43;
}
QTabBar::tab:disabled {
    background: #edf2f7;
    color: #8294a5;
}
QSplitter::handle {
    background: #d5dde5;
}
QSplitter::handle:horizontal {
    width: 6px;
}
QScrollBar:vertical, QScrollBar:horizontal {
    background: #eef2f6;
    border: 1px solid #d5dde5;
    border-radius: 5px;
}
QScrollBar::handle:vertical, QScrollBar::handle:horizontal {
    background: #9fb3c8;
    border-radius: 5px;
    min-height: 24px;
    min-width: 24px;
}
QScrollBar::handle:vertical:hover, QScrollBar::handle:horizontal:hover {
    background: #829ab1;
}
QScrollBar::add-line, QScrollBar::sub-line {
    width: 0;
    height: 0;
}
"""


def usage_percent(used: int, total: int | None) -> float | None:
    if total is None or total <= 0:
        return None

    return used / total * 100


def set_table_rows(table: QTableWidget, rows: list[list[object]]) -> None:
    sorting_enabled = table.isSortingEnabled()
    table.setSortingEnabled(False)
    table.setRowCount(len(rows))
    for row_index, row in enumerate(rows):
        for column_index, value in enumerate(row):
            if isinstance(value, (int, float)):
                item = QTableWidgetItem(f"{value:,}" if isinstance(value, int) else str(value))
            else:
                item = QTableWidgetItem(str(value))
            if isinstance(value, (int, float)) and column_index > 0:
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            table.setItem(row_index, column_index, item)
    table.resizeRowsToContents()
    table.setSortingEnabled(sorting_enabled)


def make_table(headers: list[str]) -> QTableWidget:
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setAlternatingRowColors(True)
    table.setSortingEnabled(False)
    table.horizontalHeader().setSortIndicatorShown(False)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    table.horizontalHeader().setStretchLastSection(True)
    table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    return table


class UsageBar(QWidget):
    def __init__(self, title: str) -> None:
        super().__init__()
        self.title_label = QLabel(title)
        self.title_label.setMinimumWidth(72)
        self.value_label = QLabel("-")
        self.value_label.setMinimumWidth(260)
        self.bar = QProgressBar()
        self.bar.setRange(0, 10000)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.title_label)
        layout.addWidget(self.bar, 1)
        layout.addWidget(self.value_label)

    def set_usage(self, used: int, total: int | None) -> None:
        percent = usage_percent(used, total)
        if percent is None:
            self.bar.setValue(0)
            self.bar.setFormat("无容量信息")
            self.value_label.setText(format_bytes(used))
            return

        self.bar.setValue(round(percent * 100))
        self.bar.setFormat(f"{percent:.2f}%")
        self.value_label.setText(f"{format_bytes(used)} / {format_bytes(total)}")
        if percent >= 90:
            color = "#d9480f"
        elif percent >= 75:
            color = "#f08c00"
        else:
            color = "#2f9e44"
        self.bar.setStyleSheet(f"QProgressBar::chunk {{ background: {color}; border-radius: 4px; }}")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Keil MAP 分析工具")
        self.resize(1180, 760)
        self.settings = QSettings("MapAnalysis", "KeilMapAnalyzer")
        self.summaries: list[MapSummary] = []
        self.module_all_rows: list[list[object]] = []
        self.module_rows: list[list[object]] = []
        self.symbol_all_rows: list[list[object]] = []
        self.symbol_rows: list[list[object]] = []
        self.module_sort_column = 1
        self.symbol_sort_column = 1
        self.module_sort_desc = True
        self.symbol_sort_desc = True
        self.recent_paths = self.load_recent_paths()

        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText("选择 .map 文件或工程目录")

        self.browse_file_button = QPushButton("选择 MAP")
        self.browse_folder_button = QPushButton("选择目录")
        self.browse_folder_button.setObjectName("secondaryButton")
        self.recent_button = QPushButton("最近")
        self.recent_button.setObjectName("secondaryButton")
        self.recent_menu = QMenu(self)
        self.recent_button.setMenu(self.recent_menu)
        self.analyze_button = QPushButton("开始分析")

        self.top_spin = QSpinBox()
        self.top_spin.setRange(0, 100)
        self.top_spin.setValue(10)
        self.top_spin.setSuffix(" 项")
        self.top_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.top_spin.valueChanged.connect(self.refresh_current_summary)
        self.top_up_button = QToolButton()
        self.top_up_button.setObjectName("rankArrowButton")
        self.top_up_button.setText("▲")
        self.top_up_button.setToolTip("增加排行数量")
        self.top_up_button.setFixedSize(26, 18)
        self.top_down_button = QToolButton()
        self.top_down_button.setObjectName("rankArrowButton")
        self.top_down_button.setText("▼")
        self.top_down_button.setToolTip("减少排行数量")
        self.top_down_button.setFixedSize(26, 18)
        self.flash_threshold_spin = QSpinBox()
        self.flash_threshold_spin.setRange(1, 100)
        self.flash_threshold_spin.setValue(90)
        self.flash_threshold_spin.setSuffix("%")
        self.flash_threshold_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.flash_threshold_spin.setToolTip("Flash 使用率超过该阈值时报警")
        self.ram_threshold_spin = QSpinBox()
        self.ram_threshold_spin.setRange(1, 100)
        self.ram_threshold_spin.setValue(80)
        self.ram_threshold_spin.setSuffix("%")
        self.ram_threshold_spin.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.ram_threshold_spin.setToolTip("RAM 使用率超过该阈值时报警")

        self.map_list = QListWidget()
        self.map_list.setMinimumWidth(220)
        self.map_list.currentRowChanged.connect(self.show_summary)

        self.summary_title = QLabel("请选择 .map 文件或目录后开始分析")
        self.summary_title.setStyleSheet("font-size: 15pt; font-weight: 700; color: #102a43;")
        self.summary_title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.summary_path_label = QLabel("-")
        self.summary_path_label.setWordWrap(True)
        self.summary_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.summary_path_label.setStyleSheet("color: #52606d;")
        self.summary_path_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.chip_label = QLabel("芯片型号: -")
        self.source_label = QLabel("容量来源: -")
        self.alert_label = QLabel("报警状态: -")
        self.alert_label.setStyleSheet("font-weight: 600; color: #52606d;")
        self.flash_bar = UsageBar("Flash")
        self.ram_bar = UsageBar("RAM")

        self.size_table = make_table(["项目", "大小", "说明"])
        self.region_table = make_table(["区域", "类型", "基址", "已用", "容量", "占用率"])
        self.stack_table = make_table(["名称", "状态", "地址范围", "大小", "RAM占比", "来源"])
        self.alert_table = make_table(["级别", "类别", "对象", "说明"])
        self.module_headers = ["模块名", "Total", "Flash", "RAM", "Code", "RO", "RW", "ZI"]
        self.symbol_headers = ["符号名", "大小", "地址", "类型", "Object(Section)"]
        self.module_search_edit = QLineEdit()
        self.module_search_edit.setPlaceholderText("搜索模块名或数值，例如 order.o / uart / 2048")
        self.symbol_search_edit = QLineEdit()
        self.symbol_search_edit.setPlaceholderText("搜索符号、类型或 Object，例如 pow / Data / .bss")
        self.module_table = make_table(self.module_headers)
        self.symbol_table = make_table(self.symbol_headers)
        self.size_table.setSortingEnabled(False)
        self.region_table.setSortingEnabled(False)
        self.stack_table.setSortingEnabled(False)
        self.alert_table.setSortingEnabled(False)
        self.module_table.horizontalHeader().setSortIndicatorShown(True)
        self.symbol_table.horizontalHeader().setSortIndicatorShown(True)

        self._build_ui()
        self._connect_signals()
        self.update_recent_menu()

    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        toolbar = QHBoxLayout()
        toolbar.addWidget(QLabel("路径"))
        toolbar.addWidget(self.path_edit, 1)
        toolbar.addWidget(self.browse_file_button)
        toolbar.addWidget(self.browse_folder_button)
        toolbar.addWidget(self.recent_button)
        toolbar.addWidget(QLabel("排行"))
        rank_widget = QWidget()
        rank_layout = QHBoxLayout(rank_widget)
        rank_layout.setContentsMargins(0, 0, 0, 0)
        rank_layout.setSpacing(3)
        rank_buttons = QWidget()
        rank_buttons_layout = QVBoxLayout(rank_buttons)
        rank_buttons_layout.setContentsMargins(0, 0, 0, 0)
        rank_buttons_layout.setSpacing(1)
        rank_buttons_layout.addWidget(self.top_up_button)
        rank_buttons_layout.addWidget(self.top_down_button)
        rank_layout.addWidget(self.top_spin)
        rank_layout.addWidget(rank_buttons)
        toolbar.addWidget(rank_widget)
        toolbar.addWidget(QLabel("Flash阈值"))
        toolbar.addWidget(self.flash_threshold_spin)
        toolbar.addWidget(QLabel("RAM阈值"))
        toolbar.addWidget(self.ram_threshold_spin)
        toolbar.addWidget(self.analyze_button)
        root.addLayout(toolbar)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        left_panel = QWidget()
        left_panel.setMinimumWidth(240)
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 8, 0)
        left_layout.addWidget(QLabel("分析结果"))
        left_layout.addWidget(self.map_list, 1)
        splitter.addWidget(left_panel)

        right_panel = QWidget()
        right_panel.setMinimumWidth(640)
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(8, 0, 0, 0)

        overview = QGroupBox("总体概览")
        overview_layout = QGridLayout(overview)
        overview_layout.addWidget(self.summary_title, 0, 0, 1, 2)
        overview_layout.addWidget(self.summary_path_label, 1, 0, 1, 2)
        overview_layout.addWidget(self.chip_label, 2, 0)
        overview_layout.addWidget(self.source_label, 2, 1)
        overview_layout.addWidget(self.alert_label, 3, 0, 1, 2)
        overview_layout.addWidget(self.flash_bar, 4, 0, 1, 2)
        overview_layout.addWidget(self.ram_bar, 5, 0, 1, 2)
        right_layout.addWidget(overview)

        tabs = QTabWidget()
        tabs.addTab(self.size_table, "核心占用")
        tabs.addTab(self.region_table, "区域占用")
        tabs.addTab(self.stack_table, "堆栈")
        tabs.addTab(self.alert_table, "提示/报警")
        tabs.addTab(self.make_search_tab(self.module_search_edit, self.module_table), "模块排行")
        tabs.addTab(self.make_search_tab(self.symbol_search_edit, self.symbol_table), "符号排行")
        right_layout.addWidget(tabs, 1)

        splitter.addWidget(right_panel)
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        splitter.setSizes([300, 880])
        root.addWidget(splitter, 1)

        foot = QLabel("提示: Flash = Code + RO-data + RW-data；RAM = RW-data + ZI-data。区域容量优先来自同名 .sct 文件。")
        foot.setStyleSheet("color: #52606d;")
        root.addWidget(foot)

        self.setCentralWidget(central)

    def _connect_signals(self) -> None:
        self.browse_file_button.clicked.connect(self.choose_file)
        self.browse_folder_button.clicked.connect(self.choose_folder)
        self.analyze_button.clicked.connect(self.analyze_path)
        self.path_edit.returnPressed.connect(self.analyze_path)
        self.top_up_button.clicked.connect(lambda: self.top_spin.stepUp())
        self.top_down_button.clicked.connect(lambda: self.top_spin.stepDown())
        self.flash_threshold_spin.valueChanged.connect(self.refresh_current_summary)
        self.ram_threshold_spin.valueChanged.connect(self.refresh_current_summary)
        self.module_table.horizontalHeader().sectionClicked.connect(self.sort_module_table)
        self.symbol_table.horizontalHeader().sectionClicked.connect(self.sort_symbol_table)
        self.module_table.itemDoubleClicked.connect(self.show_module_detail)
        self.symbol_table.itemDoubleClicked.connect(self.show_symbol_detail)
        self.module_search_edit.textChanged.connect(self.apply_module_filter_sort)
        self.symbol_search_edit.textChanged.connect(self.apply_symbol_filter_sort)

    @staticmethod
    def make_search_tab(search_edit: QLineEdit, table: QTableWidget) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(search_edit)
        layout.addWidget(table, 1)
        return tab

    def choose_file(self) -> None:
        filename, _ = QFileDialog.getOpenFileName(self, "选择 Keil MAP 文件", "", "MAP 文件 (*.map);;所有文件 (*.*)")
        if filename:
            self.path_edit.setText(filename)

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "选择工程目录")
        if folder:
            self.path_edit.setText(folder)

    def load_recent_paths(self) -> list[str]:
        value = self.settings.value("recent_paths", [])
        if isinstance(value, str):
            paths = [value]
        elif isinstance(value, list):
            paths = [str(path) for path in value]
        else:
            paths = []

        return [path for path in paths if path]

    def save_recent_paths(self) -> None:
        self.settings.setValue("recent_paths", self.recent_paths[:10])

    def add_recent_path(self, path: Path) -> None:
        path_text = str(path)
        self.recent_paths = [recent for recent in self.recent_paths if recent != path_text]
        self.recent_paths.insert(0, path_text)
        self.recent_paths = self.recent_paths[:10]
        self.save_recent_paths()
        self.update_recent_menu()

    def update_recent_menu(self) -> None:
        self.recent_menu.clear()
        if not self.recent_paths:
            action = self.recent_menu.addAction("暂无最近记录")
            action.setEnabled(False)
            return

        for path in self.recent_paths:
            action = self.recent_menu.addAction(path)
            action.triggered.connect(lambda checked=False, selected=path: self.open_recent_path(selected))

        self.recent_menu.addSeparator()
        clear_action = self.recent_menu.addAction("清空最近记录")
        clear_action.triggered.connect(self.clear_recent_paths)

    def open_recent_path(self, path: str) -> None:
        recent_path = Path(path)
        if not recent_path.exists():
            QMessageBox.warning(self, "路径不存在", f"最近记录已失效:\n{path}")
            self.recent_paths = [recent for recent in self.recent_paths if recent != path]
            self.save_recent_paths()
            self.update_recent_menu()
            return

        self.path_edit.setText(path)
        self.analyze_path()

    def clear_recent_paths(self) -> None:
        self.recent_paths = []
        self.save_recent_paths()
        self.update_recent_menu()

    def analyze_path(self) -> None:
        raw_path = self.path_edit.text().strip().strip('"')
        if not raw_path:
            QMessageBox.warning(self, "缺少路径", "请选择 .map 文件或工程目录。")
            return

        root = Path(raw_path).expanduser().resolve()
        if not root.exists():
            QMessageBox.critical(self, "路径不存在", str(root))
            return

        map_files = find_map_files(root)
        if not map_files:
            QMessageBox.information(self, "未找到 MAP", f"没有找到 .map 文件:\n{root}")
            return

        try:
            self.summaries = [analyze_map(path) for path in map_files]
        except Exception as exc:  # pragma: no cover - GUI error path.
            QMessageBox.critical(self, "分析失败", str(exc))
            return

        self.add_recent_path(root)

        self.map_list.clear()
        for summary in self.summaries:
            item = QListWidgetItem(summary.path.name)
            item.setToolTip(str(summary.path))
            if summary.program_size is None:
                item.setForeground(QColor("#c92a2a"))
            self.map_list.addItem(item)

        self.map_list.setCurrentRow(0)

    def refresh_current_summary(self) -> None:
        self.show_summary(self.map_list.currentRow())

    def show_summary(self, index: int) -> None:
        if index < 0 or index >= len(self.summaries):
            return

        summary = self.summaries[index]
        self.summary_title.setText(summary.path.name)
        self.summary_path_label.setText(str(summary.path))
        self.summary_path_label.setToolTip(str(summary.path))
        self.chip_label.setText(f"芯片型号: {summary.chip or '-'}")
        self.source_label.setText(f"容量来源: {format_source(summary.capacity.source)}")

        if summary.program_size:
            self.flash_bar.set_usage(summary.program_size.flash, summary.capacity.flash)
            self.ram_bar.set_usage(summary.program_size.ram, summary.capacity.ram)
        else:
            self.flash_bar.set_usage(0, summary.capacity.flash)
            self.ram_bar.set_usage(0, summary.capacity.ram)

        self.fill_size_table(summary)
        self.fill_region_table(summary)
        self.fill_stack_table(summary)
        self.fill_alert_table(summary)
        self.fill_module_table(summary)
        self.fill_symbol_table(summary)

    def fill_size_table(self, summary: MapSummary) -> None:
        size = summary.program_size
        if size is None:
            set_table_rows(self.size_table, [["Program Size", "-", "未找到 Program Size / Grand Totals 汇总"]])
            return

        rows = [
            ["Code", format_bytes(size.code), "程序代码"],
            ["RO-data", format_bytes(size.ro_data), "只读常量"],
            ["RW-data", format_bytes(size.rw_data), "已初始化的可读写数据"],
            ["ZI-data", format_bytes(size.zi_data), "零初始化数据，例如 bss"],
            ["Flash估算", format_bytes(size.flash), "Code + RO-data + RW-data"],
            ["RAM估算", format_bytes(size.ram), "RW-data + ZI-data"],
        ]
        set_table_rows(self.size_table, rows)

    def fill_region_table(self, summary: MapSummary) -> None:
        rows = []
        for region in summary.regions:
            used = region.used_size
            percent = usage_percent(used, region.max_size) if used is not None else None
            rows.append(
                [
                    region.name,
                    region.kind,
                    f"0x{region.base:08X}",
                    "-" if used is None else format_bytes(used),
                    format_bytes(region.max_size),
                    "-" if percent is None else f"{percent:.2f}%",
                ]
            )
        set_table_rows(self.region_table, rows)

    def fill_stack_table(self, summary: MapSummary) -> None:
        rows = []
        for item in summary.stack_heap:
            if item.address is None:
                address = "-"
                ram_percent = "-"
            else:
                address = f"0x{item.address:08X}~0x{item.address + item.size:08X}"
                percent = usage_percent(item.size, summary.capacity.ram)
                ram_percent = "-" if percent is None else f"{percent:.2f}%"
            status = "已链接" if item.status == "linked" else "已移除"
            rows.append([item.name, status, address, format_bytes(item.size), ram_percent, item.object_name])
        set_table_rows(self.stack_table, rows)

    def fill_alert_table(self, summary: MapSummary) -> None:
        rows = self.build_alert_rows(summary)
        set_table_rows(self.alert_table, rows)
        serious = sum(1 for row in rows if row[0] == "严重")
        warning = sum(1 for row in rows if row[0] == "警告")
        tips = sum(1 for row in rows if row[0] == "提示")

        if serious:
            self.alert_label.setText(f"报警状态: {serious} 个严重，{warning} 个警告，{tips} 个提示")
            self.alert_label.setStyleSheet("font-weight: 700; color: #c92a2a;")
        elif warning:
            self.alert_label.setText(f"报警状态: {warning} 个警告，{tips} 个提示")
            self.alert_label.setStyleSheet("font-weight: 700; color: #d9480f;")
        elif tips:
            self.alert_label.setText(f"报警状态: {tips} 个提示")
            self.alert_label.setStyleSheet("font-weight: 600; color: #52606d;")
        else:
            self.alert_label.setText("报警状态: 未发现明显风险")
            self.alert_label.setStyleSheet("font-weight: 700; color: #2f9e44;")

    def build_alert_rows(self, summary: MapSummary) -> list[list[object]]:
        rows: list[list[object]] = []
        self.add_threshold_alerts(rows, summary)
        self.add_stack_alerts(rows, summary)
        self.add_module_alerts(rows, summary)
        self.add_symbol_alerts(rows, summary)
        if not rows:
            rows.append(["提示", "总体", "当前 map", "未发现超过默认规则的可疑占用。"])
        severity_order = {"严重": 0, "警告": 1, "提示": 2}
        return sorted(rows, key=lambda row: severity_order.get(str(row[0]), 9))[:120]

    def add_threshold_alerts(self, rows: list[list[object]], summary: MapSummary) -> None:
        if not summary.program_size:
            rows.append(["警告", "总体", summary.path.name, "未解析到 Program Size / Grand Totals，无法判断 Flash/RAM 阈值。"])
            return

        flash_percent = usage_percent(summary.program_size.flash, summary.capacity.flash)
        ram_percent = usage_percent(summary.program_size.ram, summary.capacity.ram)
        self.add_usage_alert(
            rows,
            "Flash",
            flash_percent,
            self.flash_threshold_spin.value(),
            summary.program_size.flash,
            summary.capacity.flash,
        )
        self.add_usage_alert(
            rows,
            "RAM",
            ram_percent,
            self.ram_threshold_spin.value(),
            summary.program_size.ram,
            summary.capacity.ram,
        )

    @staticmethod
    def add_usage_alert(
        rows: list[list[object]],
        name: str,
        percent: float | None,
        threshold: int,
        used: int,
        total: int | None,
    ) -> None:
        if percent is None:
            rows.append(["警告", "阈值", name, f"未识别到{name}容量，当前使用量 {format_bytes(used)}。"])
            return

        usage_text = f"{percent:.2f}% ({format_bytes(used)} / {format_bytes(total)})"
        if percent >= threshold:
            rows.append(["严重", "阈值", name, f"使用率 {usage_text}，已超过阈值 {threshold}%。"])
        elif percent >= max(0, threshold - 10):
            rows.append(["警告", "阈值", name, f"使用率 {usage_text}，距离阈值 {threshold}% 较近。"])

    def add_stack_alerts(self, rows: list[list[object]], summary: MapSummary) -> None:
        for item in summary.stack_heap:
            name = item.name.upper()
            if item.status == "removed":
                rows.append(["提示", "堆栈", name, f"{item.object_name} 定义了 {format_bytes(item.size)}，但链接器已移除，未计入实际 RAM。"])
                continue

            percent = usage_percent(item.size, summary.capacity.ram)
            percent_text = "-" if percent is None else f"{percent:.2f}%"
            if "STACK" in name and item.size < 512:
                rows.append(["警告", "堆栈", name, f"Stack 预留仅 {format_bytes(item.size)}，需确认中断嵌套和调用深度是否足够。"])
            elif "STACK" in name and percent is not None and percent >= 25:
                rows.append(["提示", "堆栈", name, f"Stack 预留 {format_bytes(item.size)}，约占 RAM {percent_text}。这是静态预留，不是运行时实际峰值。"])
            elif "HEAP" in name and item.size > 0:
                rows.append(["提示", "堆栈", name, f"Heap 已链接 {format_bytes(item.size)}，如未使用 malloc/new 可考虑减小或移除。"])

    def add_module_alerts(self, rows: list[list[object]], summary: MapSummary) -> None:
        for module in summary.modules:
            lower_name = module.name.lower()
            if module.ram >= 2048:
                rows.append(["警告", "模块RAM", module.name, f"RAM 占用 {format_bytes(module.ram)}，主要关注 RW/ZI 数据。"])
            elif module.ram >= 1024:
                rows.append(["提示", "模块RAM", module.name, f"RAM 占用 {format_bytes(module.ram)}，可检查大缓冲区或 bss。"])

            if module.flash >= 8192:
                rows.append(["警告", "模块Flash", module.name, f"Flash 占用 {format_bytes(module.flash)}，建议检查是否可裁剪。"])
            elif module.flash >= 4096:
                rows.append(["提示", "模块Flash", module.name, f"Flash 占用 {format_bytes(module.flash)}，是当前较大的代码/常量模块。"])

            if lower_name in {"m_ps.l", "mf_p.l"} or lower_name in {"pow.o", "sqrt.o", "atan.o", "atan2.o"}:
                rows.append(["提示", "数学库", module.name, f"数学库相关模块占用 {format_bytes(module.flash)} Flash，若使用浮点/复杂数学函数可重点确认。"])

            if "printf" in lower_name or "scanf" in lower_name:
                rows.append(["提示", "格式化IO", module.name, f"printf/scanf 相关模块占用 {format_bytes(module.flash)} Flash，嵌入式场景可考虑裁剪格式化功能。"])

            if "hal_" in lower_name and module.flash >= 3000:
                rows.append(["提示", "HAL模块", module.name, f"HAL 模块占用 {format_bytes(module.flash)} Flash，若空间紧张可检查外设驱动裁剪。"])

    def add_symbol_alerts(self, rows: list[list[object]], summary: MapSummary) -> None:
        for symbol in summary.symbols:
            lower_name = symbol.name.lower()
            lower_type = symbol.symbol_type.lower()
            lower_object = symbol.object_section.lower()
            if "data" in lower_type and symbol.size >= 1024:
                rows.append(["警告", "大数据", symbol.name, f"变量/缓冲区大小 {format_bytes(symbol.size)}，位于 {symbol.object_section}。"])
            elif "data" in lower_type and symbol.size >= 512:
                rows.append(["提示", "大数据", symbol.name, f"变量/缓冲区大小 {format_bytes(symbol.size)}，可确认是否需要静态分配。"])

            if "code" in lower_type and symbol.size >= 2048:
                rows.append(["提示", "大函数", symbol.name, f"函数大小 {format_bytes(symbol.size)}，位于 {symbol.object_section}。"])
            elif "code" in lower_type and symbol.size >= 1024:
                rows.append(["提示", "大函数", symbol.name, f"函数大小 {format_bytes(symbol.size)}，可检查是否有可裁剪逻辑。"])

            if lower_name in {"pow", "sqrt", "atan", "atan2"}:
                rows.append(["提示", "数学函数", symbol.name, f"数学函数占用 {format_bytes(symbol.size)}，可能引入额外数学库代码。"])

            if "printf" in lower_name or "scanf" in lower_name or "printf" in lower_object or "scanf" in lower_object:
                rows.append(["提示", "格式化IO", symbol.name, f"格式化输入输出相关符号占用 {format_bytes(symbol.size)}。"])

    def fill_module_table(self, summary: MapSummary) -> None:
        self.module_all_rows = [
            [
                module.name,
                module.total,
                module.flash,
                module.ram,
                module.code,
                module.ro_data,
                module.rw_data,
                module.zi_data,
            ]
            for module in summary.modules
        ]
        self.apply_module_filter_sort()

    def fill_symbol_table(self, summary: MapSummary) -> None:
        self.symbol_all_rows = [
            [
                symbol.name,
                symbol.size,
                f"0x{symbol.address:08X}",
                symbol.symbol_type,
                symbol.object_section,
            ]
            for symbol in summary.symbols
        ]
        self.apply_symbol_filter_sort()

    def apply_module_filter_sort(self) -> None:
        self.module_rows = self.filtered_rows(self.module_all_rows, self.module_search_edit.text())
        if not self.module_search_edit.text().strip():
            self.module_rows = self.module_rows[: self.top_spin.value()]
        self.apply_module_sort()

    def apply_symbol_filter_sort(self) -> None:
        self.symbol_rows = self.filtered_rows(self.symbol_all_rows, self.symbol_search_edit.text())
        if not self.symbol_search_edit.text().strip():
            self.symbol_rows = self.symbol_rows[: self.top_spin.value()]
        self.apply_symbol_sort()

    @staticmethod
    def filtered_rows(rows: list[list[object]], query: str) -> list[list[object]]:
        words = [word.lower() for word in query.split() if word.strip()]
        if not words:
            return rows.copy()

        filtered: list[list[object]] = []
        for row in rows:
            haystack = " ".join(str(value).lower() for value in row)
            if all(word in haystack for word in words):
                filtered.append(row)
        return filtered

    def show_module_detail(self, item: QTableWidgetItem) -> None:
        row = item.row()
        values = self.table_row_values(self.module_table, row)
        if len(values) < 8:
            return

        text = (
            f"模块名: {values[0]}\n"
            f"Total: {values[1]} bytes\n"
            f"Flash: {values[2]} bytes\n"
            f"RAM: {values[3]} bytes\n"
            f"Code: {values[4]} bytes\n"
            f"RO-data: {values[5]} bytes\n"
            f"RW-data: {values[6]} bytes\n"
            f"ZI-data: {values[7]} bytes"
        )
        QMessageBox.information(self, "模块详情", text)

    def show_symbol_detail(self, item: QTableWidgetItem) -> None:
        row = item.row()
        values = self.table_row_values(self.symbol_table, row)
        if len(values) < 5:
            return

        text = (
            f"符号名: {values[0]}\n"
            f"大小: {values[1]} bytes\n"
            f"地址: {values[2]}\n"
            f"类型: {values[3]}\n"
            f"Object(Section): {values[4]}"
        )
        QMessageBox.information(self, "符号详情", text)

    @staticmethod
    def table_row_values(table: QTableWidget, row: int) -> list[str]:
        values: list[str] = []
        for column in range(table.columnCount()):
            table_item = table.item(row, column)
            values.append(table_item.text().replace(",", "") if table_item else "")
        return values

    def sort_module_table(self, column: int) -> None:
        if self.module_sort_column == column:
            self.module_sort_desc = not self.module_sort_desc
        else:
            self.module_sort_column = column
            self.module_sort_desc = column != 0
        self.apply_module_sort()

    def sort_symbol_table(self, column: int) -> None:
        if self.symbol_sort_column == column:
            self.symbol_sort_desc = not self.symbol_sort_desc
        else:
            self.symbol_sort_column = column
            self.symbol_sort_desc = column == 1
        self.apply_symbol_sort()

    def apply_module_sort(self) -> None:
        rows = sorted(
            self.module_rows,
            key=lambda row: self.sort_key(row[self.module_sort_column]),
            reverse=self.module_sort_desc,
        )
        set_table_rows(self.module_table, rows)
        self.update_sort_headers(
            self.module_table,
            self.module_headers,
            self.module_sort_column,
            self.module_sort_desc,
        )
        self.module_table.horizontalHeader().setSortIndicator(
            self.module_sort_column,
            Qt.SortOrder.DescendingOrder if self.module_sort_desc else Qt.SortOrder.AscendingOrder,
        )

    def apply_symbol_sort(self) -> None:
        rows = sorted(
            self.symbol_rows,
            key=lambda row: self.sort_key(row[self.symbol_sort_column]),
            reverse=self.symbol_sort_desc,
        )
        set_table_rows(self.symbol_table, rows)
        self.update_sort_headers(
            self.symbol_table,
            self.symbol_headers,
            self.symbol_sort_column,
            self.symbol_sort_desc,
        )
        self.symbol_table.horizontalHeader().setSortIndicator(
            self.symbol_sort_column,
            Qt.SortOrder.DescendingOrder if self.symbol_sort_desc else Qt.SortOrder.AscendingOrder,
        )

    @staticmethod
    def update_sort_headers(table: QTableWidget, headers: list[str], column: int, descending: bool) -> None:
        labels = headers.copy()
        labels[column] = f"{labels[column]} {'▼' if descending else '▲'}"
        table.setHorizontalHeaderLabels(labels)

    @staticmethod
    def sort_key(value: object) -> object:
        if isinstance(value, (int, float)):
            return value
        return str(value).lower()


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#f4f6f8"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#1f2933"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f7f9fb"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#1f2933"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#1f6feb"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#1f6feb"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8294a5"))
    app.setPalette(palette)
    app.setStyleSheet(APP_STYLE)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
