import sys
import time
import random
import ctypes
from datetime import datetime
import psutil

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QBrush, QPen, QFont, QIcon, QAction, QPixmap
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTextEdit, QFrame, QStackedWidget, QDialog, QFormLayout,
    QCheckBox, QSystemTrayIcon, QMenu
)

from config import load_config, save_config, BASE_MODELS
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


class EqualizerWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bars = [12] * 14
        self.setMinimumSize(110, 110)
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
        bar_w = max(3, (w - 24 - gap * (count - 1)) // count)
        start_x = (w - (bar_w * count + gap * (count - 1))) // 2

        for i, val in enumerate(self.bars):
            bh = max(6, int((h - 34) * (val / 100.0)))
            x = start_x + i * (bar_w + gap)
            y = h - 18 - bh
            color = QColor(46, 204, 113) if val < 55 else QColor(52, 152, 219)
            painter.setBrush(QBrush(color))
            painter.setPen(Qt.NoPen)
            painter.drawRoundedRect(x, y, bar_w, bh, 2, 2)

        painter.setPen(QColor(170, 180, 195))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(10, 16, "Звук / Активность")
class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle("Настройки Багет Визуал Редактора")
        self.setFixedSize(460, 390)
        self.setStyleSheet("""
            QDialog { background-color: #14171f; color: #eef2f7; font-family: 'Segoe UI'; }
            QLabel { color: #cbd5e1; font-size: 12px; }
            QLineEdit {
                background-color: #1e2330; color: #ffffff; border: 1px solid #334155;
                border-radius: 8px; padding: 6px; font-size: 12px;
            }
            QCheckBox { color: #e2e8f0; font-size: 12px; }
            QPushButton {
                background-color: #2563eb; color: white; border: none;
                border-radius: 8px; padding: 8px 16px; font-weight: bold;
            }
            QPushButton:hover { background-color: #1d4ed8; }
        """)

        layout = QFormLayout(self)
        layout.setSpacing(11)

        self.api_input = QLineEdit(self.cfg.get("api_key", ""))
        self.api_input.setEchoMode(QLineEdit.Password)
        self.api_input.setPlaceholderText("sk_...")
        layout.addRow("Ключ Pollinations (sk_...):", self.api_input)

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
        layout.addRow("Темы новостей (через запятую):", self.interests_input)

        self.games_input = QLineEdit(", ".join(self.cfg.get("game_processes", [])))
        layout.addRow("Процессы игр (.exe):", self.games_input)

        self.quiet_cb = QCheckBox("Отключать авто-смену режимов в заданный период")
        self.quiet_cb.setChecked(self.cfg.get("quiet_enabled", False))
        layout.addRow(self.quiet_cb)

        time_box = QHBoxLayout()
        self.q_start = QLineEdit(self.cfg.get("quiet_start", "23:00"))
        self.q_start.setFixedWidth(70)
        self.q_end = QLineEdit(self.cfg.get("quiet_end", "08:00"))
        self.q_end.setFixedWidth(70)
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
        self.cfg["api_key"] = self.api_input.text().strip()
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

        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 4, 0, 0)
        self.main_layout.setSpacing(8)
        self.main_layout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

        self.capsule = CapsuleBar(self)
        self.capsule.setFixedSize(220, 34)
        self.capsule.clicked.connect(self.toggle_expand)
        self.main_layout.addWidget(self.capsule, 0, Qt.AlignHCenter)

        self.hub_container = QWidget(self)
        self.hub_container.setFixedSize(810, 325)
        self.hub_container.hide()

        hub_layout = QHBoxLayout(self.hub_container)
        hub_layout.setContentsMargins(0, 0, 0, 0)
        hub_layout.setSpacing(10)

        self.left_card = self.make_card()
        self.left_card.setFixedWidth(250)
        left_lay = QVBoxLayout(self.left_card)
        left_lay.setContentsMargins(10, 10, 10, 10)
        left_lay.setSpacing(8)

        lbl_tools = QLabel("Инструменты")
        lbl_tools.setStyleSheet("color: #94a3b8; font-weight: bold; font-size: 11px;")
        left_lay.addWidget(lbl_tools)

        tools_body = QHBoxLayout()
        tools_body.setSpacing(8)

        self.eq_widget = EqualizerWidget(self)
        tools_body.addWidget(self.eq_widget)

        btns_col = QVBoxLayout()
        btns_col.setSpacing(6)

        self.btn_news = self.make_side_btn("Лента")
        self.btn_news.clicked.connect(self.show_news_feed)

        self.btn_clear = self.make_side_btn("Очистить")
        self.btn_clear.clicked.connect(self.clear_chat)

        self.btn_settings = self.make_side_btn("Настройки")
        self.btn_settings.clicked.connect(self.open_settings)

        btns_col.addWidget(self.btn_news)
        btns_col.addWidget(self.btn_clear)
        btns_col.addWidget(self.btn_settings)
        tools_body.addLayout(btns_col)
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

        self.main_layout.addWidget(self.hub_container, 0, Qt.AlignHCenter)

        self.refresh_button_styles()
        self.render_news_placeholder()
        self.reposition_window()

        self.monitor_timer = QTimer(self)
        self.monitor_timer.timeout.connect(self.update_telemetry_and_mode)
        self.monitor_timer.start(1000)
        self.update_telemetry_and_mode()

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
        btn.setFixedHeight(34)
        btn.setStyleSheet("""
            QPushButton {
                background-color: #1e2533; color: #e2e8f0; border: 1px solid #334155;
                border-radius: 9px; font-size: 11px; font-weight: bold; padding: 0 8px;
            }
            QPushButton:hover { background-color: #2b3548; }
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
        screen = QApplication.primaryScreen().geometry()
        if self.expanded:
            w, h = 830, 385
        else:
            w = self.capsule.width() + 20
            h = self.capsule.height() + 10
        x = (screen.width() - w) // 2
        self.setGeometry(x, 0, w, h)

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
        if not self.cfg.get("api_key"):
            self.render_news_placeholder()
            return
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
            self.refresh_button_styles()
            self.render_news_placeholder()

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
            api_key=self.cfg.get("api_key", ""),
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
