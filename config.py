import json
import os

CONFIG_PATH = "baguette_config.json"

POLLINATIONS_ENDPOINT = "https://gen.pollinations.ai/v1/chat/completions"

# 3 базовые модели из каталога Pollinations (названия и ID можно поменять под свои)
BASE_MODELS = {
    "fast": ("Быстрая", "openai"),
    "smart": ("Умная", "deepseek"),
    "pro": ("Мощная", "claude")
}

DEFAULT_CONFIG = {
    "api_key": "",
    "api_base_url": POLLINATIONS_ENDPOINT,
    "model_preset": "fast",   # fast | smart | pro
    "custom_models": {
        "fast": "openai",
        "smart": "deepseek",
        "pro": "claude"
    },
    "ai_style": "friend",     # simple | friend | classic
    "mode": "auto",           # auto | desktop | work | game
    "quiet_enabled": False,
    "quiet_start": "23:00",
    "quiet_end": "08:00",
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
        return merged
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass
