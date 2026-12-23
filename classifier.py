"""
NLP-детектор и объяснимая оценка риска NARCOGUARD AI.
ВАЖНО: система выявляет только признаки риска для аналитической проверки
и НЕ устанавливает виновность человека или канала.
"""
import os
import pickle
import re
from typing import Dict, List

LABEL_META = {
    "info": {
        "title": "Информационная публикация",
        "risk": "Низкий риск",
        "color": "#10B981",
        "recommendation": "Дополнительная проверка не требуется.",
    },
    "educational": {
        "title": "Образовательная / профилактическая публикация",
        "risk": "Низкий риск",
        "color": "#10B981",
        "recommendation": "Контекст профилактический или учебный. Проверка не требуется.",
    },
    "ambiguous": {
        "title": "Неоднозначная публикация",
        "risk": "Средний риск",
        "color": "#F59E0B",
        "recommendation": "Рекомендуется ручная проверка контекста уполномоченным аналитиком.",
    },
    "suspicious_commercial": {
        "title": "Признаки подозрительного коммерческого предложения",
        "risk": "Высокий риск",
        "color": "#EF4444",
        "recommendation": "Передать результат на приоритетную проверку специалисту МВД.",
    },
}

RISK_KEYWORDS = {
    "коммерческие маркеры": ["прайс", "опт", "розница", "скидка", "акция", "оплата", "криптовалют", "на карту", "выплат", "залог"],
    "признаки скрытого контакта": ["в личку", "в лс", "анонимн", "оператор", "резервн", "закрыт", "переходник", "кодовое слово", "напрямую"],
    "маркеры доставки/сбыта": ["раскладк", "клад", "координат", "курьер", "запрещ", "магазин", "посылк", "пакет", "доставк"],
    "профилактический/учебный контекст": ["лекци", "профилактик", "школьник", "студент", "реабилитац", "памятк", "педагог", "здоров", "безопасност"],
}


def detect_language(text: str) -> str:
    t = text.lower()
    if any(ch in t for ch in "ўқғҳ"):
        return "Узбекский (кириллица)"
    if re.search(r"[а-яё]", t):
        return "Русский"
    if any(word in t for word in ["va", "uchun", "bilan", "yoshlar", "xavfsizlik"]):
        return "Узбекский (латиница)"
    if re.search(r"[a-z]", t):
        return "Английский / латиница"
    return "Не определён"


def extract_reasons(text: str) -> List[str]:
    t = text.lower()
    reasons = []
    for group_name, words in RISK_KEYWORDS.items():
        matched = [w for w in words if w in t]
        if matched:
            reasons.append(f"{group_name.capitalize()}: {', '.join(matched[:4])}.")
    if not reasons:
        reasons.append("Явных словарных маркеров не обнаружено; оценка основана на общем контексте текста.")
    return reasons


class NarcoGuardClassifier:
    def __init__(self, model_path: str = "model.pkl"):
        self.model_path = model_path
        self.pipeline = None
        if os.path.exists(model_path):
            try:
                with open(model_path, "rb") as f:
                    self.pipeline = pickle.load(f)
            except Exception:
                self.pipeline = None

    def _heuristic_predict(self, text: str) -> Dict:
        t = text.lower()
        edu_hits = sum(1 for w in RISK_KEYWORDS["профилактический/учебный контекст"] if w in t)
        comm_hits = sum(1 for w in RISK_KEYWORDS["коммерческие маркеры"] if w in t)
        anon_hits = sum(1 for w in RISK_KEYWORDS["признаки скрытого контакта"] if w in t)
        deliv_hits = sum(1 for w in RISK_KEYWORDS["маркеры доставки/сбыта"] if w in t)

        risk_score = comm_hits * 2 + anon_hits * 2 + deliv_hits * 2 - edu_hits * 2
        if edu_hits >= 1 and comm_hits == 0 and deliv_hits <= 1:
            return {"label": "educational", "confidence": min(0.92, 0.65 + edu_hits * 0.08)}
        if risk_score >= 5:
            return {"label": "suspicious_commercial", "confidence": min(0.95, 0.62 + risk_score * 0.04)}
        if risk_score >= 2:
            return {"label": "ambiguous", "confidence": min(0.84, 0.55 + risk_score * 0.05)}
        return {"label": "info", "confidence": 0.72}

    def analyze(self, text: str) -> Dict:
        cleaned = " ".join(text.strip().split())
        if not cleaned:
            raise ValueError("Пустой текст для анализа.")

        lang = detect_language(cleaned)
        reasons = extract_reasons(cleaned)

        if self.pipeline is not None:
            proba = self.pipeline.predict_proba([cleaned])[0]
            classes = list(self.pipeline.classes_)
            best_idx = int(proba.argmax())
            label = str(classes[best_idx])
            confidence = float(proba[best_idx])
            engine = "ML (TF-IDF + Logistic Regression)"
            prob_map = {LABEL_META[c]["title"]: round(float(p), 3) for c, p in zip(classes, proba)}
        else:
            fallback = self._heuristic_predict(cleaned)
            label = fallback["label"]
            confidence = fallback["confidence"]
            engine = "Эвристический резервный режим (обучите model.pkl)"
            prob_map = {}

        meta = LABEL_META[label]
        return {
            "text": cleaned,
            "language": lang,
            "label": label,
            "category_title": meta["title"],
            "risk_level": meta["risk"],
            "risk_color": meta["color"],
            "confidence": round(confidence, 3),
            "reasons": reasons,
            "recommendation": meta["recommendation"],
            "status": "Требует проверки" if label in ("ambiguous", "suspicious_commercial") else "Проверено (низкий риск)",
            "engine": engine,
            "probabilities": prob_map,
        }
