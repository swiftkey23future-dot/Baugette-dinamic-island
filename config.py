import json
import os

CONFIG_PATH = "baguette_config.json"
POLLINATIONS_ENDPOINT = "https://pollinations.ai"

# Пул из 2 ключей с автоматической подменой при сбое первого
POLLINATIONS_KEYS = [
    "sk_NiDbkWpB3mSELj3pLUfvKJr9BIaHQVuW",
    "sk_S854ulDZTvJ7uGwAcD0A4NZpleUmZDTd"
]

BASE_MODELS = {
    "fast": ("Быстрая", "openai"),
    "smart": ("Умная", "deepseek"),
    "pro": ("Мощная", "claude")
}

ALL_TOOLS = {
    "equalizer": "Живой эквалайзер",
    "uptime": "Время работы ПК",
    "ram_killer": "Авто-очистка ОЗУ",
    "news": "Лента по интересам",
    "notes": "Быстрые заметки",
    "clear": "Кнопка очистки чата"
}

POSITIONS = {
    "top_center": "Сверху по центру",
    "top_left": "Сверху слева",
    "top_right": "Сверху справа",
    "bottom_center": "Снизу по центру"
}

# Критические процессы Windows, которые НИКОГДА нельзя закрывать
SYSTEM_PROTECTED_PROCESSES = {
    "system", "idle", "registry", "smss.exe", "csrss.exe", "wininit.exe",
    "services.exe", "lsass.exe", "svchost.exe", "winlogon.exe", "dwm.exe",
    "explorer.exe", "taskmgr.exe", "sihost.exe", "fontdrvhost.exe",
    "ctfmon.exe", "runtimebroker.exe", "searchhost.exe", "startmenuexperiencehost.exe",
    "shellexperiencehost.exe", "textinputhost.exe", "audiodg.exe", "conhost.exe",
    "msmpeng.exe", "nissrv.exe", "securityhealthservice.exe", "spoolsv.exe",
    "python.exe", "pythonw.exe", "baguettevisualeditor.exe"
}

DEFAULT_CONFIG = {
    "api_base_url": POLLINATIONS_ENDPOINT,
    "model_preset": "fast",
    "custom_models": {
        "fast": "openai",
        "smart": "deepseek",
        "pro": "claude"
    },
    "ai_style": "friend",
    "mode": "auto",
    "position": "top_center",
    "offset_x": 0,
    "offset_y": 0,
    "quiet_enabled": False,
    "quiet_start": "23:00",
    "quiet_end": "08:00",
    "ram_auto_kill": False,
    "ram_limit_mb": 650,
    "ram_whitelist": [
        "chrome.exe",
        "yandex.exe",
        "msedge.exe",
        "firefox.exe",
        "Telegram.exe",
        "Discord.exe",
        "steam.exe",
        "steamwebhelper.exe",
        "Code.exe",
        "obs64.exe"
    ],
    "enabled_tools": {
        "equalizer": True,
        "uptime": True,
        "ram_killer": True,
        "news": True,
        "notes": True,
        "clear": True
    },
    "custom_apps": [
        {"title": "Браузер", "cmd": "chrome.exe"},
        {"title": "Блокнот", "cmd": "notepad.exe"}
    ],
    "quick_note": "",
    "interests": [
        "Разработка игр на Python",
        "Танки и военная техника",
        "Новые смартфоны и чипы",
        "Brawl Stars и киберспорт"
    ],
    "game_processes": [
        "Sprocket.exe",
        "aces.exe",
        "hoi4.exe",
        "aoh2.exe",
        "Minecraft.exe",
        "javaw.exe",
        "Battlefield1.exe",
        "GTAIV.exe"
    ]
}

STYLE_PROMPTS = {
    "simple": (
        "Ты Багет ИИ Мини. Отвечай максимально коротко, чётко и по делу (1-3 предложения). "
        "Без воды, без кавычек и без звёздочек."
    ),
    "friend": (
        "Ты Багет ИИ Мини — дружелюбный и энергичный цифровой напарник на рабочем столе. "
        "Общайся живо, на ты, с юмором, но помогай чётко. Не используй кавычки и звёздочки."
    ),
    "classic": (
        "Ты Багет ИИ Мини — классический умный ассистент. Отвечай структурированно, подробно и грамотно. "
        "Не используй кавычки и звёздочки."
    )
}


def load_config():
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULT_CONFIG)
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        merged = DEFAULT_CONFIG.copy()
        merged.update(data)
        merged.pop("api_key", None)
        tools = DEFAULT_CONFIG["enabled_tools"].copy()
        tools.update(data.get("enabled_tools", {}))
        merged["enabled_tools"] = tools
        return merged
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(cfg):
    try:
        clean_cfg = {k: v for k, v in cfg.items() if k != "api_key"}
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(clean_cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
