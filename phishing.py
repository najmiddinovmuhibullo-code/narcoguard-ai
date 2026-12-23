"""
Модуль проверки ссылок, сайтов и публичных адресов Telegram-каналов/ботов
на признаки фишинга и мошенничества (NARCOGUARD AI).

Работает локально по объяснимым правилам (без взлома, без обхода API
и без доступа к закрытым чатам).
"""
import re
from typing import Dict, List
from urllib.parse import urlparse

SHORTENERS = {
    "bit.ly", "tinyurl.com", "clck.ru", "t.co", "is.gd", "cutt.ly",
    "rb.gy", "shorturl.at", "vk.cc", "goo.su", "ow.ly", "surl.li",
}

SUSPICIOUS_TLDS = {
    ".xyz", ".top", ".click", ".buzz", ".monster", ".icu", ".shop",
    ".loan", ".work", ".club", ".gq", ".ml", ".tk", ".cf", ".ga",
    ".vip", ".cam", ".rest", ".support", ".online", ".site",
}

# Бренды и сервисы, которые часто подделывают (включая популярные в Узбекистане)
PROTECTED_BRANDS = [
    "telegram", "whatsapp", "instagram", "facebook", "google", "apple",
    "click", "payme", "uzcard", "humo", "uzum", "gov.uz", "my.gov",
    "sber", "tinkoff", "binance", "ton", "hamster", "bank",
]

URL_PHISH_WORDS = [
    "login", "signin", "verify", "secure", "update", "account", "auth",
    "bonus", "gift", "free", "claim", "wallet", "airdrop", "prize",
    "premium", "stars", "support", "restore", "confirm", "unlock",
    "bank", "pay", "card", "pass", "code", "sms", "promo", "win",
]

TEXT_PHISH_WORDS = [
    "выигрыш", "приз", "бонус", "бесплатн", "подар", "премиум", "звезд",
    "код из смс", "подтвердите аккаунт", "войдите", "авторизац", "блокировк",
    "заблокирован", "введите данные", "номер карты", "cvv", "парол", "перевод",
    "быстрый заработок", "инвестиц", "удвоим", "акция только сегодня",
    "ro'yxatdan o'tish", "sovg'a", "yutuq", "bonus", "parol", "karta",
    "tasdiqlang", "pul o'tkazma",
]


def _normalize_url(raw: str) -> str:
    val = raw.strip()
    if not val:
        return ""
    if val.startswith("@"):
        return f"https://t.me/{val[1:]}"
    if val.startswith("t.me/"):
        return f"https://{val}"
    if not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", val):
        return f"http://{val}"
    return val


def _looks_like_ip(host: str) -> bool:
    return bool(re.match(r"^\d{1,3}(\.\d{1,3}){3}$", host))


def analyze_phishing(url_or_channel: str, description: str = "") -> Dict:
    raw = (url_or_channel or "").strip()
    desc = (description or "").strip()
    if not raw and not desc:
        raise ValueError("Введите ссылку, @username канала или описание для проверки.")

    score = 0
    reasons: List[str] = []
    target_type = "Описание / текст"
    normalized = ""
    host = ""
    is_telegram = False

    if raw:
        normalized = _normalize_url(raw)
        parsed = urlparse(normalized)
        host = (parsed.hostname or "").lower()
        path = (parsed.path or "").lower()
        query = (parsed.query or "").lower()
        full_lower = normalized.lower()

        is_telegram = host in ("t.me", "telegram.me", "telegram.dog") or raw.startswith("@")
        target_type = "Telegram-канал / бот" if is_telegram else "Веб-сайт / ссылка"

        # 1. Протокол
        if parsed.scheme == "http" and not raw.startswith("@"):
            score += 12
            reasons.append("Незащищённый протокол HTTP (нет шифрования HTTPS).")

        # 2. Символ @ в URL (часто используют для маскировки настоящего сайта)
        if "@" in raw and not raw.startswith("@"):
            score += 28
            reasons.append("В ссылке есть символ «@» — частый приём скрытой подмены адреса.")

        # 3. IP-адрес вместо домена
        if host and _looks_like_ip(host):
            score += 35
            reasons.append("Вместо обычного имени сайта используется IP-адрес.")

        # 4. Punycode (подмена букв кириллицей/символами)
        if "xn--" in host:
            score += 32
            reasons.append("Обнаружен punycode (xn--) — возможна подмена похожих букв в домене.")

        # 5. Сервис сокращения ссылок
        if host in SHORTENERS:
            score += 22
            reasons.append(f"Используется сокращатель ссылок ({host}), скрывающий конечный адрес.")

        # 6. Опасные/дешёвые доменные зоны
        for tld in SUSPICIOUS_TLDS:
            if host.endswith(tld):
                score += 18
                reasons.append(f"Подозрительная доменная зона ({tld}), часто встречающаяся в фишинге.")
                break

        # 7. Слишком много поддоменов или дефисов
        if host.count(".") >= 3:
            score += 16
            reasons.append("Слишком много поддоменов — характерно для маскировочных страниц.")
        if host.count("-") >= 3:
            score += 14
            reasons.append("В адресе много дефисов — возможная имитация известного сервиса.")

        # 8. Слишком длинный URL
        if len(normalized) > 90:
            score += 10
            reasons.append("Необычно длинная ссылка с лишними параметрами.")

        # 9. Имитация известных брендов
        clean_host = re.sub(r"[^a-z0-9.]", "", host)
        leet_host = (
            clean_host.replace("0", "o")
            .replace("1", "l")
            .replace("3", "e")
            .replace("4", "a")
            .replace("5", "s")
        )
        for brand in PROTECTED_BRANDS:
            if is_telegram and brand == "telegram":
                continue
            official_ok = (
                host == brand
                or host.endswith(f".{brand}.com")
                or host.endswith(f".{brand}.uz")
                or host == f"{brand}.com"
                or host == f"{brand}.uz"
                or host == f"{brand}.org"
                or host == "t.me"
            )
            if (brand in host or brand in leet_host) and not official_ok:
                score += 30
                reasons.append(f"Адрес напоминает известный сервис «{brand}», но отличается от официального.")
                break

        # 10. Фишинговые слова в адресе/пути
        url_text = f"{host} {path} {query}"
        matched_url = [w for w in URL_PHISH_WORDS if w in url_text]
        if matched_url:
            add_pts = min(32, len(matched_url) * 11)
            score += add_pts
            reasons.append(f"В адресе есть слова-приманки: {', '.join(matched_url[:5])}.")

        # 11. Пригласительные ссылки Telegram (joinchat / +hash)
        if is_telegram and ("/joinchat/" in full_lower or "/+" in full_lower):
            score += 15
            reasons.append("Закрытая пригласительная ссылка Telegram — невозможно оценить содержание заранее.")

        # 12. Имя бота с подозрительными словами
        if is_telegram and ("bot" in path or "free" in path or "gift" in path or "verify" in path or "login" in path or "auth" in path):
            score += 16
            reasons.append("Имя Telegram-бота/канала содержит признаки запроса входа или обещаний подарков.")

    # 13. Проверка описания / текста сообщения
    if desc:
        d_low = desc.lower()
        matched_desc = [w for w in TEXT_PHISH_WORDS if w in d_low]
        if matched_desc:
            score += min(35, len(matched_desc) * 12)
            reasons.append(f"В описании обнаружены фишинговые призывы: {', '.join(matched_desc[:5])}.")

    score = max(0, min(100, score))

    if score >= 50:
        level = "Высокий риск"
        color = "#EF4444"
        category = "Выраженные признаки фишинга / мошенничества"
        rec = "НЕ переходить по ссылке и НЕ вводить личные данные или коды из SMS. Передать аналитику для проверки."
        status = "Требует проверки"
    elif score >= 22:
        level = "Средний риск"
        color = "#F59E0B"
        category = "Подозрительная ссылка или канал"
        rec = "Соблюдать осторожность: проверить домен и владельца вручную перед любыми действиями."
        status = "Требует проверки"
    else:
        level = "Низкий риск"
        color = "#10B981"
        category = "Явных признаков фишинга не найдено"
        rec = "Локальная проверка не выявила опасных маркеров, но при сомнениях сверьтесь с официальным сайтом."
        status = "Проверено (низкий риск)"

    if not reasons:
        reasons.append("Явных технических или словарных признаков фишинга не обнаружено.")

    return {
        "text": f"{raw}" + (f" | Описание: {desc}" if desc else ""),
        "target_type": target_type,
        "normalized_url": normalized or "—",
        "language": "URL / текст",
        "category_title": category,
        "risk_level": level,
        "risk_color": color,
        "risk_score": score,
        "confidence": round(score / 100.0 if score >= 22 else max(0.65, 1.0 - score / 100.0), 3),
        "reasons": reasons,
        "recommendation": rec,
        "status": status,
        "engine": "Антифишинг-модуль (локальные эвристики URL + Telegram)",
    }
