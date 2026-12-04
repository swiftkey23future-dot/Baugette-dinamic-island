import sys
import os
import time
import random
import ctypes
import subprocess
from datetime import datetime
import psutil

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QFont, QIcon, QAction, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTextEdit, QFrame, QStackedWidget, QDialog, QFormLayout,
    QCheckBox, QSystemTrayIcon, QMenu, QScrollArea, QComboBox, QSpinBox
)

from config import (
    load_config, save_config, BASE_MODELS, ALL_TOOLS,
    POSITIONS, SYSTEM_PROTECTED_PROCESSES
)
from ai_worker import PollinationsWorker


def get_active_process_name():
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            proc = psutil.Process(pid.value)
            return proc.name()
    except Exception:
        pass
    return ""


def get_pc_uptime_str():
    uptime_sec = int(time.time() - psutil.boot_time())
    days, rem = divmod(uptime_sec, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, _ = divmod(rem, 60)
    if days > 0:
        return f"ПК: {days}д {hours}ч {minutes}м"
    return f"ПК: {hours}ч {minutes}м"


def kill_heavy_processes(cfg):
    limit_mb = max(150, int(cfg.get("ram_limit_mb", 650)))
    whitelist = {x.strip().lower() for x in cfg.get("ram_whitelist", []) if x.strip()}
    games = {x.strip().lower() for x in cfg.get("game_processes", []) if x.strip()}
    active_proc = get_active_process_name().lower()
    my_pid = os.getpid()

    killed_info = []
    freed_mb = 0

    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            pid = proc.info["pid"]
            if pid <= 4 or pid == my_pid:
                continue
            name = (proc.info["name"] or "").strip()
            name_low = name.lower()
            if not name_low:
                continue

            if (
                name_low in SYSTEM_PROTECTED_PROCESSES
                or name_low in whitelist
                or name_low in games
                or name_low == active_proc
            ):
                continue

            mem_info = proc.info["memory_info"]
            if not mem_info:
                continue
            rss_mb = mem_info.rss / (1024 * 1024)

            if rss_mb >= limit_mb:
                proc.terminate()
                killed_info.append(f"{name} ({int(rss_mb)} МБ)")
                freed_mb += int(rss_mb)
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue
        except Exception:
            continue

    return killed_info, freed_mb
class EqualizerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bars = [12] * 14
        self.setMinimumSize(105, 95)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_bars)
        self.timer.start(80)

    def update_bars(self):
        cpu_factor = max(15, int(psutil.cpu_percent(interval=None)))
        for i in range(len(self.bars)):
            target = random.randint(10, min(95, 25 + cpu_factor))
            self.bars[i] = int(self.bars[i] * 0.55 + target * 0.45)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()

        painter.setBrush(QBrush(QColor(22, 26, 34, 230)))
        painter.setPen(QPen(QColor(55, 65, 85, 160), 1))
        painter.drawRoundedRect(0, 0, w, h, 14, 14)

        count = len(self.bars)
        gap = 4
        bar_w = max(3, (w - 20 - gap * (count - 1)) // count)
        start_x = (w - (bar_w * count + gap * (count - 1))) // 2

        for i, val in enumerate(self.bars):
            bh = max(6, int((h - 32) * (val / 100.0)))
            x = start_x + i * (bar_w + gap)
            y = h - 14 - bh
            color = QColor(46, 204, 113) if val < 55 else QColor(52, 152, 219)
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x, y, bar_w, bh, 2, 2)

        painter.setPen(QColor(170, 180, 195))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(10, 15, "Нагрузка")


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Настройки Багет Визуал Редактора 1.1")
        self.setFixedSize(520, 620)
        self.setStyleSheet("""
            QDialog { background-color: #14171f; color: #eef2f7; font-family: 'Segoe UI'; }
            QLabel { color: #cbd5e1; font-size: 12px; }
            QLineEdit, QTextEdit, QComboBox, QSpinBox {
                background-color: #1e2330; color: #ffffff; border: 1px solid #334155;
                border-radius: 8px; padding: 5px; font-size: 12px;
            }
            QCheckBox { color: #e2e8f0; font-size: 11px; }
            QPushButton {
                background-color: #2563eb; color: white; border: none;
                border-radius: 8px; padding: 8px 16px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1d4ed8; }
        """)

        layout = QFormLayout(self)
        layout.setSpacing(8)

        pos_row = QHBoxLayout()
        self.pos_combo = QComboBox()
        for k, title in POSITIONS.items():
            self.pos_combo.addItem(title, k)
        cur_pos = self.cfg.get("position", "top_center")
        idx = self.pos_combo.findData(cur_pos)
        if idx >= 0:
            self.pos_combo.setCurrentIndex(idx)

        self.off_x = QSpinBox()
        self.off_x.setRange(-1920, 1920)
        self.off_x.setValue(int(self.cfg.get("offset_x", 0)))
        self.off_x.setPrefix("X: ")

        self.off_y = QSpinBox()
        self.off_y.setRange(-1080, 1080)
        self.off_y.setValue(int(self.cfg.get("offset_y", 0)))
        self.off_y.setPrefix("Y: ")

        pos_row.addWidget(self.pos_combo, 2)
        pos_row.addWidget(self.off_x, 1)
        pos_row.addWidget(self.off_y, 1)
        layout.addRow("Позиция островка:", pos_row)

        ram_row = QHBoxLayout()
        self.ram_auto_cb = QCheckBox("Авто-закрывать жрущие ОЗУ")
        self.ram_auto_cb.setChecked(self.cfg.get("ram_auto_kill", False))
        self.ram_limit_spin = QSpinBox()
        self.ram_limit_spin.setRange(200, 8192)
        self.ram_limit_spin.setSingleStep(50)
        self.ram_limit_spin.setValue(int(self.cfg.get("ram_limit_mb", 650)))
        self.ram_limit_spin.setSuffix(" МБ")
        ram_row.addWidget(self.ram_auto_cb)
        ram_row.addWidget(self.ram_limit_spin)
        layout.addRow("Контроль памяти:", ram_row)

        self.ram_wl_input = QLineEdit(", ".join(self.cfg.get("ram_whitelist", [])))
        layout.addRow("Не закрывать (белый список):", self.ram_wl_input)
        tools_box = QVBoxLayout()
        tools_box.setSpacing(2)
        self.tool_checkboxes = {}
        enabled = self.cfg.get("enabled_tools", {})
        for key, title in ALL_TOOLS.items():
            cb = QCheckBox(title)
            cb.setChecked(enabled.get(key, True))
            tools_box.addWidget(cb)
            self.tool_checkboxes[key] = cb
        layout.addRow("Активные модули:", tools_box)

        self.apps_edit = QTextEdit()
        self.apps_edit.setFixedHeight(65)
        self.apps_edit.setPlaceholderText("Браузер | chrome.exe\nТелеграм | Telegram.exe")
        lines = [
            f"{i.get('title', '').strip()} | {i.get('cmd', '').strip()}"
            for i in self.cfg.get("custom_apps", [])
            if i.get("title") and i.get("cmd")
        ]
        self.apps_edit.setPlainText("\n".join(lines))
        layout.addRow("Кнопки запуска\n(Название | .exe):", self.apps_edit)

        cm = self.cfg.get("custom_models", {"fast": "openai", "smart": "deepseek", "pro": "claude"})
        self.m_fast = QLineEdit(cm.get("fast", "openai"))
        self.m_smart = QLineEdit(cm.get("smart", "deepseek"))
        self.m_pro = QLineEdit(cm.get("pro", "claude"))
        models_box = QHBoxLayout()
        models_box.addWidget(self.m_fast)
        models_box.addWidget(self.m_smart)
        models_box.addWidget(self.m_pro)
        layout.addRow("3 базовые модели (ID):", models_box)

        self.interests_input = QLineEdit(", ".join(self.cfg.get("interests", [])))
        layout.addRow("Темы новостей:", self.interests_input)

        self.games_input = QLineEdit(", ".join(self.cfg.get("game_processes", [])))
        layout.addRow("Процессы игр (.exe):", self.games_input)

        self.quiet_cb = QCheckBox("Блокировать авто-смену режимов в период")
        self.quiet_cb.setChecked(self.cfg.get("quiet_enabled", False))
        layout.addRow(self.quiet_cb)

        time_box = QHBoxLayout()
        self.q_start = QLineEdit(self.cfg.get("quiet_start", "23:00"))
        self.q_start.setFixedWidth(65)
        self.q_end = QLineEdit(self.cfg.get("quiet_end", "08:00"))
        self.q_end.setFixedWidth(65)
        time_box.addWidget(QLabel("С:"))
        time_box.addWidget(self.q_start)
        time_box.addWidget(QLabel("До:"))
        time_box.addWidget(self.q_end)
        time_box.addStretch()
        layout.addRow("Период блокировки:", time_box)

        save_btn = QPushButton("Сохранить настройки")
        save_btn.clicked.connect(self.save_and_close)
        layout.addRow(save_btn)

    def save_and_close(self):
        self.cfg["position"] = self.pos_combo.currentData()
        self.cfg["offset_x"] = self.off_x.value()
        self.cfg["offset_y"] = self.off_y.value()

        self.cfg["ram_auto_kill"] = self.ram_auto_cb.isChecked()
        self.cfg["ram_limit_mb"] = self.ram_limit_spin.value()
        self.cfg["ram_whitelist"] = [x.strip() for x in self.ram_wl_input.text().split(",") if x.strip()]

        self.cfg["enabled_tools"] = {
            k: cb.isChecked() for k, cb in self.tool_checkboxes.items()
        }

        parsed_apps = []
        for raw_line in self.apps_edit.toPlainText().splitlines():
            if "|" in raw_line:
                parts = raw_line.split("|", 1)
                title, cmd = parts[0].strip(), parts[1].strip()
                if title and cmd:
                    parsed_apps.append({"title": title, "cmd": cmd})
        self.cfg["custom_apps"] = parsed_apps

        self.cfg["custom_models"] = {
            "fast": self.m_fast.text().strip() or "openai",
            "smart": self.m_smart.text().strip() or "deepseek",
            "pro": self.m_pro.text().strip() or "claude"
        }
        self.cfg["interests"] = [x.strip() for x in self.interests_input.text().split(",") if x.strip()]
        self.cfg["game_processes"] = [x.strip() for x in self.games_input.text().split(",") if x.strip()]
        self.cfg["quiet_enabled"] = self.quiet_cb.isChecked()
        self.cfg["quiet_start"] = self.q_start.text().strip() or "23:00"
        self.cfg["quiet_end"] = self.q_end.text().strip() or "08:00"
        save_config(self.cfg)
        self.accept()
class CapsuleBar(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state = "desktop"
        self.click_count = 0
        self.last_click_time = 0.0
        self.status_text = "Багет ИИ  •  18:00"
        self.setCursor(Qt.PointingHandCursor)

    def set_state(self, state: str, text: str):
        self.state = state
        self.status_text = text
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.state == "game":
                now = time.time()
                if now - self.last_click_time > 0.7:
                    self.click_count = 0
                self.click_count += 1
                self.last_click_time = now
                self.update()
                if self.click_count >= 5:
                    self.click_count = 0
                    self.clicked.emit()
            else:
                self.click_count = 0
                self.clicked.emit()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        h = self.height()

        if self.state == "game":
            bg = QColor(14, 17, 23, 145)
            border = QColor(56, 189, 248, 120)
        elif self.state == "work":
            bg = QColor(10, 12, 16, 245)
            border = QColor(60, 68, 82, 180)
        else:
            bg = QColor(12, 14, 20, 240)
            border = QColor(80, 95, 120, 170)

        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(1, 1, w - 2, h - 2, h // 2, h // 2)

        if self.state == "game" and self.click_count > 0:
            prog_w = int((w - 8) * (self.click_count / 5.0))
            painter.setBrush(QBrush(QColor(56, 189, 248, 90)))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(4, 3, prog_w, h - 6, (h - 6) // 2, (h - 6) // 2)

        painter.setPen(QColor(235, 242, 250))
        font_size = 8 if self.state == "work" else 9
        painter.setFont(QFont("Segoe UI", font_size, QFont.Bold))
        label = self.status_text
        if self.state == "game" and self.click_count > 0:
            label = f"Открытие: {self.click_count}/5"
        painter.drawText(self.rect(), Qt.AlignCenter, label)
class BaguetteOverlay(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.expanded = False
        self.current_visual_state = "desktop"
        self.chat_history = []
        self.worker = None
        self.ram_tick_counter = 0

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 4, 0, 4)
        self.main_layout.setSpacing(8)
        self.main_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        self.capsule = CapsuleBar(self)
        self.capsule.setFixedSize(220, 34)
        self.capsule.clicked.connect(self.toggle_expand)

        self.hub_container = QWidget(self)
        self.hub_container.setFixedSize(820, 330)
        self.hub_container.hide()

        hub_layout = QHBoxLayout(self.hub_container)
        hub_layout.setContentsMargins(0, 0, 0, 0)
        hub_layout.setSpacing(10)

        self.left_card = self.make_card()
        self.left_card.setFixedWidth(265)
        left_lay = QVBoxLayout(self.left_card)
        left_lay.setContentsMargins(10, 10, 10, 10)
        left_lay.setSpacing(6)

        lbl_tools = QLabel("Инструменты и запуск")
        lbl_tools.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 11px;")
        left_lay.addWidget(lbl_tools)

        tools_body = QHBoxLayout()
        tools_body.setSpacing(8)

        left_col = QVBoxLayout()
        left_col.setSpacing(6)

        self.eq_widget = EqualizerWidget(self)
        left_col.addWidget(self.eq_widget)

        self.uptime_label = QLabel(get_pc_uptime_str())
        self.uptime_label.setAlignment(Qt.AlignCenter)
        self.uptime_label.setStyleSheet("""
            QLabel {
                background-color: #161b24; color: #38bdf8; border: 1px solid #293548;
                border-radius: 8px; padding: 4px 6px; font-size: 10px; font-weight: bold;
            }
        """)
        left_col.addWidget(self.uptime_label)
        left_col.addStretch()

        tools_body.addLayout(left_col)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; } QWidget { background: transparent; }")

        self.btns_container = QWidget()
        self.btns_col = QVBoxLayout(self.btns_container)
        self.btns_col.setContentsMargins(0, 0, 2, 0)
        self.btns_col.setSpacing(5)
        scroll.setWidget(self.btns_container)

        tools_body.addWidget(scroll, 1)
        left_lay.addLayout(tools_body)

        self.center_card = self.make_card()
        center_lay = QVBoxLayout(self.center_card)
        center_lay.setContentsMargins(12, 10, 12, 10)
        center_lay.setSpacing(8)

        self.stack = QStackedWidget(self)

        self.news_view = QTextEdit(self)
        self.news_view.setReadOnly(True)
        self.news_view.setStyleSheet(self.text_area_style())
        self.stack.addWidget(self.news_view)

        self.chat_view = QTextEdit(self)
        self.chat_view.setReadOnly(True)
        self.chat_view.setStyleSheet(self.text_area_style())
        self.stack.addWidget(self.chat_view)

        self.notes_edit = QTextEdit(self)
        self.notes_edit.setPlaceholderText("Быстрые заметки — сохраняются автоматически...")
        self.notes_edit.setPlainText(self.cfg.get("quick_note", ""))
        self.notes_edit.setStyleSheet(self.text_area_style())
        self.notes_edit.textChanged.connect(self.save_quick_note)
        self.stack.addWidget(self.notes_edit)

        center_lay.addWidget(self.stack)

        input_row = QHBoxLayout()
        input_row.setSpacing(6)
        self.prompt_input = QLineEdit(self)
        self.prompt_input.setPlaceholderText("Спросить Багет ИИ Мини (Enter — отправить)...")
        self.prompt_input.setStyleSheet("""
            QLineEdit {
                background-color: #1c222e; color: #f8fafc; border: 1px solid #334155;
                border-radius: 10px; padding: 7px 10px; font-size: 12px;
            }
            QLineEdit:focus { border: 1px solid #38bdf8; }
        """)
        self.prompt_input.returnPressed.connect(self.send_prompt)

        self.send_btn = QPushButton("→", self)
        self.send_btn.setFixedSize(36, 32)
        self.send_btn.setCursor(Qt.PointingHandCursor)
        self.send_btn.setStyleSheet("""
            QPushButton {
                background-color: #2563eb; color: white; border-radius: 10px;
                font-weight: bold; font-size: 14px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
        """)
        self.send_btn.clicked.connect(self.send_prompt)

        input_row.addWidget(self.prompt_input)
        input_row.addWidget(self.send_btn)
        center_lay.addLayout(input_row)
        self.right_card = self.make_card()
        self.right_card.setFixedWidth(145)
        right_lay = QVBoxLayout(self.right_card)
        right_lay.setContentsMargins(10, 8, 10, 8)
        right_lay.setSpacing(4)

        lbl_modes = QLabel("Режимы")
        lbl_modes.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 10px;")
        right_lay.addWidget(lbl_modes)

        self.mode_buttons = {}
        for key, title in [("auto", "Авто"), ("desktop", "Стол"), ("work", "Работа"), ("game", "Игра")]:
            b = self.make_mode_btn(title)
            b.clicked.connect(lambda checked=False, k=key: self.set_manual_mode(k))
            right_lay.addWidget(b)
            self.mode_buttons[key] = b

        lbl_ai = QLabel("Стиль ИИ")
        lbl_ai.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 10px; margin-top: 3px;")
        right_lay.addWidget(lbl_ai)

        self.style_buttons = {}
        for key, title in [("simple", "Простой"), ("friend", "Друг"), ("classic", "Классика")]:
            b = self.make_mode_btn(title)
            b.clicked.connect(lambda checked=False, k=key: self.set_ai_style(k))
            right_lay.addWidget(b)
            self.style_buttons[key] = b

        lbl_models = QLabel("Модель")
        lbl_models.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 10px; margin-top: 3px;")
        right_lay.addWidget(lbl_models)

        self.model_buttons = {}
        for key, (title, _) in BASE_MODELS.items():
            b = self.make_mode_btn(title)
            b.clicked.connect(lambda checked=False, k=key: self.set_model_preset(k))
            right_lay.addWidget(b)
            self.model_buttons[key] = b

        right_lay.addStretch()

        hub_layout.addWidget(self.left_card)
        hub_layout.addWidget(self.center_card, 1)
        hub_layout.addWidget(self.right_card)

        self.apply_layout_order()
        self.rebuild_tools_panel()
        self.refresh_button_styles()
        self.render_news_placeholder()
        self.reposition_window()

        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.update_telemetry_and_mode)
        self.monitor_timer.start(1000)
        self.update_telemetry_and_mode()

    def apply_layout_order(self):
        while self.main_layout.count():
            self.main_layout.takeAt(0)
        pos = self.cfg.get("position", "top_center")
        if pos == "bottom_center":
            self.main_layout.addWidget(self.hub_container, 0, Qt.AlignHCenter)
            self.main_layout.addWidget(self.capsule, 0, Qt.AlignHCenter)
        else:
            self.main_layout.addWidget(self.capsule, 0, Qt.AlignHCenter)
            self.main_layout.addWidget(self.hub_container, 0, Qt.AlignHCenter)

    def rebuild_tools_panel(self):
        while self.btns_col.count():
            item = self.btns_col.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        tools = self.cfg.get("enabled_tools", {})
        has_eq = tools.get("equalizer", True)
        has_up = tools.get("uptime", True)
        self.eq_widget.setVisible(has_eq)
        self.uptime_label.setVisible(has_up)
        self.left_card.setFixedWidth(265 if (has_eq or has_up) else 150)

        if tools.get("ram_killer", True):
            is_on = self.cfg.get("ram_auto_kill", False)
            btn_ram_auto = self.make_ram_btn(f"Авто-ОЗУ: {'ВКЛ' if is_on else 'ВЫКЛ'}", is_on)
            btn_ram_auto.clicked.connect(self.toggle_ram_auto_kill)
            self.btns_col.addWidget(btn_ram_auto)

            btn_ram_now = self.make_side_btn("Очистить ОЗУ")
            btn_ram_now.clicked.connect(self.run_manual_ram_clean)
            self.btns_col.addWidget(btn_ram_now)

        if tools.get("news", True):
            btn_news = self.make_side_btn("Лента")
            btn_news.clicked.connect(self.show_news_feed)
            self.btns_col.addWidget(btn_news)

        if tools.get("notes", True):
            btn_notes = self.make_side_btn("Заметки")
            btn_notes.clicked.connect(self.show_notes_pad)
            self.btns_col.addWidget(btn_notes)

        if tools.get("clear", True):
            btn_clear = self.make_side_btn("Очистить чат")
            btn_clear.clicked.connect(self.clear_chat)
            self.btns_col.addWidget(btn_clear)

        for app_item in self.cfg.get("custom_apps", []):
            title = app_item.get("title", "").strip()
            cmd = app_item.get("cmd", "").strip()
            if title and cmd:
                btn_app = self.make_app_btn(title)
                btn_app.clicked.connect(lambda checked=False, c=cmd: self.launch_custom_app(c))
                self.btns_col.addWidget(btn_app)

        btn_settings = self.make_side_btn("Настройки")
        btn_settings.clicked.connect(self.open_settings)
        self.btns_col.addWidget(btn_settings)
        self.btns_col.addStretch()

    def toggle_ram_auto_kill(self):
        self.cfg["ram_auto_kill"] = not self.cfg.get("ram_auto_kill", False)
        save_config(self.cfg)
        self.rebuild_tools_panel()
        state_word = "включено" if self.cfg["ram_auto_kill"] else "выключено"
        limit = self.cfg.get("ram_limit_mb", 650)
        self.stack.setCurrentIndex(1)
        self.chat_view.append(
            f"<span style='color:#fbbf24;'><b>ОЗУ-контроль:</b></span> Авто-закрытие процессов свыше {limit} МБ {state_word}.<br>"
        )

    def run_manual_ram_clean(self):
        killed, freed = kill_heavy_processes(self.cfg)
        self.stack.setCurrentIndex(1)
        if killed:
            listed = ", ".join(killed)
            self.chat_view.append(
                f"<span style='color:#34d399;'><b>Очистка ОЗУ:</b></span> Закрыто: {listed}. Освобождено ~{freed} МБ.<br>"
            )
        else:
            limit = self.cfg.get("ram_limit_mb", 650)
            self.chat_view.append(
                f"<span style='color:#94a3b8;'><b>Очистка ОЗУ:</b></span> Лишних процессов тяжелее {limit} МБ не найдено.<br>"
            )

    def launch_custom_app(self, cmd: str):
        try:
            subprocess.Popen(cmd, shell=True)
        except Exception as e:
            self.stack.setCurrentIndex(1)
            self.chat_view.append(f"<span style='color:#f87171;'>Не удалось запустить {cmd}: {e}</span><br>")

    def show_notes_pad(self):
        self.stack.setCurrentIndex(2)

    def save_quick_note(self):
        self.cfg["quick_note"] = self.notes_edit.toPlainText()
        save_config(self.cfg)
    def make_card(self):
        frame = QFrame(self)
        frame.setStyleSheet("""
            QFrame {
                background-color: rgba(15, 18, 25, 242);
                border: 1px solid rgba(71, 85, 105, 160);
                border-radius: 18px;
            }
        """)
        return frame

    def make_side_btn(self, text):
        btn = QPushButton(text, self)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(26)
        btn.setStyleSheet("""
            QPushButton {
                background-color: #1e2533; color: #e2e8f0; border: 1px solid #334155;
                border-radius: 8px; font-size: 11px; font-weight: bold; padding: 0 8px;
            }
            QPushButton:hover { background-color: #2b3548; }
        """)
        return btn

    def make_ram_btn(self, text, active: bool):
        btn = QPushButton(text, self)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(26)
        if active:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #b45309; color: #fef3c7; border: 1px solid #f59e0b;
                    border-radius: 8px; font-size: 11px; font-weight: bold; padding: 0 8px;
                }
                QPushButton:hover { background-color: #d97706; }
            """)
        else:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #27201c; color: #cbd5e1; border: 1px solid #57534e;
                    border-radius: 8px; font-size: 11px; font-weight: bold; padding: 0 8px;
                }
                QPushButton:hover { background-color: #3a2f29; }
            """)
        return btn

    def make_app_btn(self, text):
        btn = QPushButton(text, self)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(26)
        btn.setStyleSheet("""
            QPushButton {
                background-color: #162a3a; color: #7dd3fc; border: 1px solid #0284c7;
                border-radius: 8px; font-size: 11px; font-weight: bold; padding: 0 8px;
            }
            QPushButton:hover { background-color: #1e3a52; }
        """)
        return btn

    def make_mode_btn(self, text):
        btn = QPushButton(text, self)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFixedHeight(21)
        return btn

    def text_area_style(self):
        return """
            QTextEdit {
                background-color: #141821; color: #e2e8f0; border: none;
                border-radius: 10px; padding: 6px; font-size: 12px;
            }
        """

    def refresh_button_styles(self):
        active_mode = self.cfg.get("mode", "auto")
        for k, btn in self.mode_buttons.items():
            if k == active_mode:
                btn.setStyleSheet("QPushButton { background-color: #2563eb; color: white; border-radius: 6px; font-size: 10px; font-weight: bold; }")
            else:
                btn.setStyleSheet("QPushButton { background-color: #1e2533; color: #94a3b8; border-radius: 6px; font-size: 10px; } QPushButton:hover { background-color: #293245; }")

        active_style = self.cfg.get("ai_style", "friend")
        for k, btn in self.style_buttons.items():
            if k == active_style:
                btn.setStyleSheet("QPushButton { background-color: #059669; color: white; border-radius: 6px; font-size: 10px; font-weight: bold; }")
            else:
                btn.setStyleSheet("QPushButton { background-color: #1e2533; color: #94a3b8; border-radius: 6px; font-size: 10px; } QPushButton:hover { background-color: #293245; }")

        active_model = self.cfg.get("model_preset", "fast")
        for k, btn in self.model_buttons.items():
            if k == active_model:
                btn.setStyleSheet("QPushButton { background-color: #7c3aed; color: white; border-radius: 6px; font-size: 10px; font-weight: bold; }")
            else:
                btn.setStyleSheet("QPushButton { background-color: #1e2533; color: #94a3b8; border-radius: 6px; font-size: 10px; } QPushButton:hover { background-color: #293245; }")

    def set_manual_mode(self, mode_key):
        self.cfg["mode"] = mode_key
        save_config(self.cfg)
        self.refresh_button_styles()
        self.update_telemetry_and_mode()

    def set_ai_style(self, style_key):
        self.cfg["ai_style"] = style_key
        save_config(self.cfg)
        self.refresh_button_styles()

    def set_model_preset(self, preset_key):
        self.cfg["model_preset"] = preset_key
        save_config(self.cfg)
        self.refresh_button_styles()

    def is_quiet_time(self):
        if not self.cfg.get("quiet_enabled", False):
            return False
        try:
            now_t = datetime.now().strftime("%H:%M")
            s = self.cfg.get("quiet_start", "23:00")
            e = self.cfg.get("quiet_end", "08:00")
            if s <= e:
                return s <= now_t <= e
            return now_t >= s or now_t <= e
        except Exception:
            return False

    def detect_visual_state(self):
        manual = self.cfg.get("mode", "auto")
        if manual != "auto":
            return manual
        if self.is_quiet_time():
            return "work"

        proc = get_active_process_name().lower()
        games = [g.lower() for g in self.cfg.get("game_processes", [])]
        if proc in games:
            return "game"
        if proc in ("", "explorer.exe", "shellexperiencehost.exe", "searchhost.exe"):
            return "desktop"
        return "work"

    def update_telemetry_and_mode(self):
        state = self.detect_visual_state()
        self.current_visual_state = state
        now_str = datetime.now().strftime("%H:%M")

        if self.uptime_label.isVisible():
            self.uptime_label.setText(get_pc_uptime_str())

        if self.cfg.get("ram_auto_kill", False):
            self.ram_tick_counter += 1
            if self.ram_tick_counter >= 8:
                self.ram_tick_counter = 0
                killed, freed = kill_heavy_processes(self.cfg)
                if killed and self.expanded:
                    self.chat_view.append(
                        f"<span style='color:#fbbf24;'><b>Авто-ОЗУ:</b></span> Закрыто {', '.join(killed)} (-{freed} МБ).<br>"
                    )

        if state == "game":
            self.capsule.setFixedSize(215, 26)
            cpu = int(psutil.cpu_percent(interval=None))
            ram = int(psutil.virtual_memory().percent)
            est_fps = max(30, 144 - int(cpu * 0.4))
            self.capsule.set_state("game", f"FPS ~{est_fps}  |  CPU {cpu}%  |  RAM {ram}%")
        elif state == "work":
            self.capsule.setFixedSize(135, 22)
            self.capsule.set_state("work", f"Багет  •  {now_str}")
        else:
            self.capsule.setFixedSize(210, 34)
            self.capsule.set_state("desktop", f"Багет ИИ  •  {now_str}")

        self.reposition_window()

    def reposition_window(self):
        screen = QApplication.primaryScreen().availableGeometry()
        if self.expanded:
            w, h = 840, 390
        else:
            w = self.capsule.width() + 20
            h = self.capsule.height() + 10

        pos = self.cfg.get("position", "top_center")
        ox = int(self.cfg.get("offset_x", 0))
        oy = int(self.cfg.get("offset_y", 0))

        if pos == "top_left":
            x = screen.x() + 12 + ox
            y = screen.y() + oy
        elif pos == "top_right":
            x = screen.x() + screen.width() - w - 12 + ox
            y = screen.y() + oy
        elif pos == "bottom_center":
            x = screen.x() + (screen.width() - w) // 2 + ox
            y = screen.y() + screen.height() - h - 4 + oy
        else:
            x = screen.x() + (screen.width() - w) // 2 + ox
            y = screen.y() + oy

        self.setGeometry(x, y, w, h)

    def toggle_expand(self):
        self.expanded = not self.expanded
        if self.expanded:
            self.hub_container.show()
            if not self.chat_history:
                self.show_news_feed()
        else:
            self.hub_container.hide()
        self.reposition_window()

    def render_news_placeholder(self):
        interests = ", ".join(self.cfg.get("interests", []))
        self.news_view.setHtml(
            f"<div style='color:#38bdf8; font-weight:bold; margin-bottom:6px;'>Лента под твои интересы</div>"
            f"<div style='color:#94a3b8; font-size:11px; margin-bottom:8px;'>Темы: {interests}</div>"
            f"<div style='color:#cbd5e1;'>Нажми кнопку <b>Лента</b> слева, чтобы Багет ИИ Мини собрал свежую подборку фактов и идей по твоим темам, или сразу напиши вопрос в поле снизу.</div>"
        )

    def show_news_feed(self):
        self.stack.setCurrentIndex(0)
        interests = ", ".join(self.cfg.get("interests", []))
        prompt = (
            f"Сделай короткую интересную подборку из 3 свежих заметок или идей по моим интересам: {interests}. "
            f"Каждый пункт с новой строки, очень бодро и без воды."
        )
        self.news_view.setPlainText("Обновляю ленту по твоим интересам...")
        self.run_ai(prompt, target="news")

    def clear_chat(self):
        self.chat_history.clear()
        self.chat_view.clear()
        self.stack.setCurrentIndex(0)
        self.render_news_placeholder()

    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec():
            self.cfg = load_config()
            self.apply_layout_order()
            self.rebuild_tools_panel()
            self.refresh_button_styles()
            self.render_news_placeholder()
            self.reposition_window()

    def send_prompt(self):
        text = self.prompt_input.text().strip()
        if not text:
            return
        self.prompt_input.clear()
        self.stack.setCurrentIndex(1)
        self.chat_view.append(f"<span style='color:#38bdf8;'><b>Ты:</b></span> {text}")
        self.chat_history.append(f"Пользователь: {text}")
        self.run_ai(text, target="chat")

    def run_ai(self, prompt_text, target="chat"):
        if self.worker and self.worker.isRunning():
            return
        self.send_btn.setEnabled(False)
        preset = self.cfg.get("model_preset", "fast")
        model_id = self.cfg.get("custom_models", {}).get(preset, "openai")

        self.worker = PollinationsWorker(
            prompt=prompt_text,
            style_key=self.cfg.get("ai_style", "friend"),
            history=self.chat_history if target == "chat" else [],
            model_id=model_id,
            base_url=self.cfg.get("api_base_url", "https://pollinations.ai")
        )
        self.worker.finished.connect(lambda ans: self.on_ai_done(ans, target))
        self.worker.error.connect(lambda err: self.on_ai_error(err, target))
        self.worker.start()

    def on_ai_done(self, ans, target):
        self.send_btn.setEnabled(True)
        if target == "news":
            formatted = ans.replace("\n", "<br><br>")
            self.news_view.setHtml(f"<div style='color:#38bdf8; font-weight:bold; margin-bottom:6px;'>Подборка для тебя</div>{formatted}")
        else:
            self.chat_history.append(f"Ассистент: {ans}")
            self.chat_view.append(f"<span style='color:#34d399;'><b>Багет ИИ:</b></span> {ans}<br>")

    def on_ai_error(self, err, target):
        self.send_btn.setEnabled(True)
        if target == "news":
            self.news_view.setPlainText(err)
        else:
            self.chat_view.append(f"<span style='color:#f87171;'>{err}</span><br>")


def create_tray_icon(app, overlay):
    pix = QPixmap(32, 32)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QBrush(QColor(37, 99, 235)))
    p.setPen(Qt.NoPen)
    p.drawEllipse(2, 2, 28, 28)
    p.setPen(QColor(255, 255, 255))
    p.setFont(QFont("Segoe UI", 14, QFont.Bold))
    p.drawText(pix.rect(), Qt.AlignCenter, "Б")
    p.end()

    tray = QSystemTrayIcon(QIcon(pix), app)
    menu = QMenu()

    act_toggle = QAction("Открыть / Свернуть остров", menu)
    act_toggle.triggered.connect(overlay.toggle_expand)
    menu.addAction(act_toggle)

    act_clean = QAction("Очистить ОЗУ сейчас", menu)
    act_clean.triggered.connect(overlay.run_manual_ram_clean)
    menu.addAction(act_clean)

    act_settings = QAction("Настройки", menu)
    act_settings.triggered.connect(overlay.open_settings)
    menu.addAction(act_settings)

    menu.addSeparator()
    act_exit = QAction("Выход", menu)
    act_exit.triggered.connect(app.quit)
    menu.addAction(act_exit)

    tray.setContextMenu(menu)
    tray.show()
    return tray


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    overlay = BaguetteOverlay()
    overlay.show()
    tray = create_tray_icon(app, overlay)
    sys.exit(app.exec())
