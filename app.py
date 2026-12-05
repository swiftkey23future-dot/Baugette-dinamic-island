import os
from flask import Flask, request, jsonify
import requests

app = Flask(__name__)

KEYS = [
    os.environ.get("KEY_1", "sk_NiDbkWpB3mSELj3pLUfvKJr9BIaHQVuW"),
    os.environ.get("KEY_2", "sk_S854ulDZTvJ7uGwAcD0A4NZpleUmZDTd")
]
ENDPOINT = "https://pollinations.ai"
PUBLIC_FALLBACK = "https://pollinations.ai"


@app.route("/", methods=["GET"])
def health():
    return "Baguette AI Mini Server Online", 200


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    messages = data.get("messages", [])
    model = data.get("model", "openai")

    # 1. Пробуем по очереди оба ключа на основном шлюзе Pollinations
    for idx, key in enumerate(KEYS):
        clean_key = key.strip()
        if not clean_key:
            continue
        try:
            resp = requests.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {clean_key}", "Content-Type": "application/json"},
                json={"model": model, "messages": messages, "temperature": 0.7},
                timeout=25
            )
            if resp.status_code == 200:
                res_json = resp.json()
                reply = res_json["choices"][0]["message"]["content"]
                return jsonify({"reply": reply, "source": f"key_{idx + 1}"})
        except Exception:
            continue

    # 2. Если оба ключа исчерпали лимит — добиваем через публичный шлюз без ключа
    try:
        resp = requests.post(
            PUBLIC_FALLBACK,
            headers={"Content-Type": "application/json"},
            json={"model": "openai", "messages": messages, "temperature": 0.7},
            timeout=25
        )
        if resp.status_code == 200:
            res_json = resp.json()
            reply = res_json["choices"][0]["message"]["content"]
            return jsonify({"reply": reply, "source": "public_fallback"})
    except Exception:
        pass

    return jsonify({"error": "Сервер не смог получить ответ от моделей"}), 502


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
