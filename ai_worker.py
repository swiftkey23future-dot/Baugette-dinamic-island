import requests
from PySide6.QtCore import QThread, Signal
from config import STYLE_PROMPTS, POLLINATIONS_ENDPOINT


class PollinationsWorker(QThread):
    finished = Signal(str)
    error = Signal(str)

    def __init__(self, api_key: str, prompt: str, style_key: str, history: list,
                 model_id: str = "openai", base_url: str = POLLINATIONS_ENDPOINT):
        super().__init__()
        self.api_key = api_key.strip()
        self.prompt = prompt
        self.style_key = style_key
        self.history = history
        self.model_id = model_id.strip() or "openai"
        self.base_url = base_url.strip() or POLLINATIONS_ENDPOINT

    def run(self):
        if not self.api_key:
            self.error.emit("Не указан ключ Pollinations (sk_...). Открой Настройки слева и вставь ключ.")
            return
        try:
            sys_prompt = STYLE_PROMPTS.get(self.style_key, STYLE_PROMPTS["friend"])
            messages = [{"role": "system", "content": sys_prompt}]

            for item in self.history[-8:]:
                if item.startswith("Пользователь: "):
                    messages.append({"role": "user", "content": item[14:]})
                elif item.startswith("Ассистент: "):
                    messages.append({"role": "assistant", "content": item[11:]})
            messages.append({"role": "user", "content": self.prompt})

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model_id,
                "messages": messages,
                "temperature": 0.7
            }

            resp = requests.post(self.base_url, headers=headers, json=payload, timeout=35)
            if resp.status_code != 200:
                self.error.emit(f"Ошибка Pollinations ({resp.status_code}): {resp.text[:180]}")
                return

            data = resp.json()
            raw_text = data["choices"][0]["message"]["content"]
            text = (raw_text or "").replace("*", "").replace('"', "").replace("«", "").replace("»", "")
            self.finished.emit(text.strip() or "Пустой ответ от модели.")
        except Exception as e:
            self.error.emit(f"Ошибка сети: {e}")
