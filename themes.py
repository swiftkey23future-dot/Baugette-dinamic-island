from PySide6.QtGui import QColor

BASE_THEMES = {
    "black": {
        "name": "Чёрная (базовая)",
        "card_bg": "rgba(13, 15, 20, 245)",
        "inner_bg": "#181c24",
        "text": "#f1f5f9",
        "subtext": "#94a3b8",
        "btn_bg": "#1f2532",
        "btn_hover": "#2b3344"
    },
    "blue": {
        "name": "Синяя (базовая)",
        "card_bg": "rgba(11, 20, 38, 245)",
        "inner_bg": "#132647",
        "text": "#eff6ff",
        "subtext": "#93c5fd",
        "btn_bg": "#183059",
        "btn_hover": "#204075"
    },
    "white": {
        "name": "Белая (базовая)",
        "card_bg": "rgba(244, 246, 250, 245)",
        "inner_bg": "#e2e8f0",
        "text": "#0f172a",
        "subtext": "#475569",
        "btn_bg": "#cbd5e1",
        "btn_hover": "#94a3b8"
    }
}

ACCENT_COLORS = {
    "emerald": ("Зелёный (как на макете)", "#10b981", "#0b291d"),
    "blue": ("Синий неон", "#3b82f6", "#112240"),
    "red": ("Красный", "#ef4444", "#2b1115"),
    "purple": ("Фиолетовый", "#8b5cf6", "#1e1338"),
    "orange": ("Оранжевый", "#f97316", "#2e180b"),
    "cyan": ("Бирюзовый", "#06b6d4", "#0c2830")
}


def get_theme_palette(cfg):
    base_key = cfg.get("base_theme", "black")
    base = BASE_THEMES.get(base_key, BASE_THEMES["black"]).copy()

    acc_key = cfg.get("accent_color", "emerald")
    custom_hex = cfg.get("custom_accent_hex", "").strip()

    if acc_key == "custom" and custom_hex:
        accent = custom_hex
        c = QColor(custom_hex)
        tint = f"rgba({c.red()}, {c.green()}, {c.blue()}, 45)"
    else:
        _, accent, tint = ACCENT_COLORS.get(acc_key, ACCENT_COLORS["emerald"])

    base["accent"] = accent
    base["accent_tint"] = tint
    return base
