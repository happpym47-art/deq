"""Средство запуска своего демо в личном чате бота. Python 3.10+."""
import json
import logging
import os
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

# ==============================================================================
# НАСТРОЙКИ (Заполните это, если не можете настроить Environment Variables на хостинге)
# ==============================================================================
# ⚠️ ВАЖНО: Вставьте сюда НОВЫЙ токен, полученный в @BotFather!
FALLBACK_BOT_TOKEN = "9266013035:AAGBV48O35jL9ZeVpv-B1bU5iq-_5mQ74AE"  
FALLBACK_MINI_APP_URL = "https://whg130550.samp.date"
FALLBACK_OWNER_USER_ID = "6309656889"
# ==============================================================================

log = logging.getLogger("launcher")
COMMANDS = frozenset({"/start", "/app", "/help"})

def parse_config(env):
    # Берем из переменных окружения (приоритет), а если их нет — из резервных настроек выше
    token = env.get("BOT_TOKEN", FALLBACK_BOT_TOKEN).strip()
    url = env.get("MINI_APP_URL", FALLBACK_MINI_APP_URL).strip()
    owner = env.get("OWNER_USER_ID", FALLBACK_OWNER_USER_ID).strip()

    if not token or token == "ВАШ_НОВЫЙ_ТОКЕН_ОТ_BOTFATHER":
        raise ValueError(
            "Не указан токен бота!\n"
            "1. Впишите реальный токен в переменную FALLBACK_BOT_TOKEN в начале этого файла.\n"
            "2. Или настройте переменную окружения BOT_TOKEN в панели управления хостингом."
        )
        
    if not re.fullmatch(r"[0-9]{5,}:[A-Za-z0-9_-]{20,}", token):
        raise ValueError("Токен некорректен. Проверьте его в @BotFather. Он должен выглядеть как 123456789:ABCdefGHIjklMNOpqrsTUVwxyz")
        
    if not url:
        raise ValueError("Не указан MINI_APP_URL. Проверьте настройки.")
        
    try:
        p = urlsplit(url)
        if p.scheme != "https" or not p.hostname or p.username or p.password or p.fragment:
            raise ValueError
        _ = p.port
        if p.hostname in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError
    except ValueError:
        raise ValueError("MINI_APP_URL должен указывать на доступный HTTPS-адрес демо (не localhost).") from None
    
    if owner and (not owner.isdecimal() or not 1 <= int(owner) < 2**53):
        raise ValueError("OWNER_USER_ID должен быть положительным числовым ID (например, 6309656889).")
        
    return token, url, (int(owner) if owner else None)

class APIError(Exception):
    def __init__(self, code, retry_after=0):
        self.code = code
        self.retry_after = retry_after
        super().__init__(f"Код API: {code}")

def api_call(token, method, params, timeout=35):
    req = Request(
        "https://api.telegram.org/bot" + token + "/" + method,
        data=json.dumps(params, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=timeout) as response:
            data = json.load(response)
    except HTTPError as exc:
        try:
            payload = json.loads(exc.read(65536))
            retry = int(payload.get("parameters", {}).get("retry_after", 0))
        except (ValueError, TypeError, AttributeError):
            retry = 0
        raise APIError(exc.code, retry) from None
    except (URLError, TimeoutError, ValueError):
        raise APIError(0) from None
    
    if not isinstance(data, dict) or not data.get("ok"):
        raise APIError(0)
    return data["result"]

def response_for(update, url, owner=None):
    msg = update.get("message", {})
    if not isinstance(msg, dict):
        return None
    sender, chat = msg.get("from", {}), msg.get("chat", {})
    if not isinstance(sender, dict) or not isinstance(chat, dict) or chat.get("type") != "private":
        return None
    sender_id, chat_id = sender.get("id"), chat.get("id")
    if sender.get("is_bot") or not isinstance(sender_id, int) or chat_id != sender_id:
        return None
    if owner is not None and owner != sender_id:
        return None
    content = msg.get("text", "")
    if not isinstance(content, str):
        return None
    raw = content.strip().split(maxsplit=1)
    if not raw or raw[0].lower() not in COMMANDS:
        return None
    return {
        "chat_id": chat_id,
        "text": "Открой мастерскую: собери коллекцию вымышленных подарков и улучшай предметы. Это демо без платежей.",
        "reply_markup": {"inline_keyboard": [[{"text": "Открыть мастерскую", "web_app": {"url": url}}]]},
        "link_preview_options": {"is_disabled": True},
    }

def run(token, url, owner):
    offset = 0
    log.info("Лаунчер запущен. Для остановки нажми Ctrl+C.")
    
    # Принудительно удаляем webhook, чтобы гарантировать работу getUpdates на хостинге (избегает ошибки 409)
    try:
        api_call(token, "deleteWebhook", {"drop_pending_updates": True})
        log.info("Webhook удален, long polling активирован.")
    except APIError:
        pass 

    while True:
        try:
            updates = api_call(token, "getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message"]})
            for update in updates:
                reply = response_for(update, url, owner)
                if reply is not None:
                    try:
                        api_call(token, "sendMessage", reply)
                    except APIError as exc:
                        if exc.code not in {400, 403}: 
                            raise
                offset = update["update_id"] + 1
        except APIError as exc:
            if exc.code in {401, 409}:
                log.error("Не удалось запустить: проверь токен (401) или останови другой процесс этого бота (409).")
                return 1
            log.warning("Сбой связи. Повтор позже. Код %s.", exc.code)
            time.sleep(max(3, min(3600, exc.retry_after)))
    return 0

def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        return run(*parse_config(os.environ))
    except ValueError as exc:
        log.error("Ошибка конфигурации: %s", exc)
        return 2
    except KeyboardInterrupt:
        log.info("Остановлено пользователем.")
        return 0

if __name__ == "__main__":
    raise SystemExit(main())
