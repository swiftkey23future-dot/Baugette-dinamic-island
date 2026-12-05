import requests
from PySide6.QtCore import QThread, Signal
from config import STYLE_PROMPTS

# Вставь сюда свою ссылку от Render + /chat
SERVER_URL = "https://onrender.com"


class PollinationsWorker(QThread):
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, prompt: str, style_key: str = "friend",
                 history: list = None, model_id: str = "openai",
                 base_url: str = SERVER_URL):
        super().__init__()
        self.prompt = prompt
        self.style_key = style_key
        self.history = history or []
        self.model_id = model_id.strip() or "openai"

    def run(self):
        sys_prompt = STYLE_PROMPTS.get(self.style_key, STYLE_PROMPTS["friend"])
        messages = [{"role": "system", "content": sys_prompt}]

        for item in self.history[-8:]:
            if item.startswith("Пользователь: "):
                messages.append({"role": "user", "content": item[14:]})
            elif item.startswith("Ассистент: "):
                messages.append({"role": "assistant", "content": item[11:]})
        messages.append({"role": "user", "content": self.prompt})

        try:
            # Увеличенный таймаут (45 сек) на случай пробуждения бесплатного Render после сна
            resp = requests.post(
                SERVER_URL,
                json={"model": self.model_id, "messages": messages},
                timeout=45
            )
            if resp.status_code == 200:
                data = resp.json()
                raw_text = data.get("reply", "")
                text = (raw_text or "").replace("*", "").replace('"', "").replace("«", "").replace("»", "")
                self.finished.emit(text.strip() or "Пустой ответ от сервера.")
            else:
                self.error.emit(f"Ошибка сервера ({resp.status_code}): {resp.text[:140]}")
        except Exception as e:
            self.error.emit(f"Сервер просыпается или недоступен: {e}")
