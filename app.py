"""
Веб-интерфейс прототипа NARCOGUARD AI на Streamlit.
Запуск: python -m streamlit run app.py
"""
import pandas as pd
import plotly.express as px
import streamlit as st

from classifier import NarcoGuardClassifier
from database import clear_checks, init_db, list_checks, save_check
from phishing import analyze_phishing
from report import build_pdf_report

st.set_page_config(
    page_title="NARCOGUARD AI — Аналитика рисков и антифишинг",
    page_icon="🛡️",
    layout="wide",
)

st.markdown("""
<style>
    .ng-banner {
        background: linear-gradient(135deg, #071A23 0%, #0F766E 100%);
        padding: 20px 26px;
        border-radius: 14px;
        color: #FFFFFF;
        margin-bottom: 18px;
    }
    .ng-banner h1 { margin: 0; font-size: 28px; letter-spacing: 0.5px; }
    .ng-banner p { margin: 4px 0 0 0; opacity: 0.9; font-size: 14px; }
    .ng-badge {
        display: inline-block;
        padding: 6px 14px;
        border-radius: 999px;
        color: #FFFFFF;
        font-weight: 700;
        font-size: 14px;
        margin-bottom: 8px;
    }
</style>
""", unsafe_allow_html=True)

init_db()
detector = NarcoGuardClassifier("model.pkl")

st.markdown("""
<div class="ng-banner">
    <h1>🛡️ NARCOGUARD AI</h1>
    <p>Анализ открытых публикаций, детектор признаков наркосбыта и проверка ссылок/каналов на фишинг (демо для хакатона МВД)</p>
</div>
""", unsafe_allow_html=True)

menu = st.sidebar.radio(
    "Навигация",
    [
        "Главная панель",
        "Проверка текста",
        "Проверка ссылок / фишинг",
        "История проверок",
        "Отчёты PDF",
        "О проекте",
    ],
)
st.sidebar.markdown("---")
st.sidebar.caption("Демо-режим: проверка выполняется локально на учебных примерах. Система оценивает признаки риска, а не виновность.")

DEMO_SAMPLES = {
    "Образовательная статья (низкий риск)": "В Ташкенте прошла открытая лекция для студентов о здоровом образе жизни и профилактике зависимостей.",
    "Спорное сообщение (средний риск)": "Тестовый пример: подскажите контакт оператора, предыдущий профиль перестал отвечать со вчерашнего дня.",
    "Подозрительная реклама (высокий риск)": "Тестовый пример: свежий прайс на закрытую продукцию, опт и розница, анонимный контакт через резервный канал, оплата переводом.",
}

PHISH_SAMPLES = {
    "Официальный сайт (низкий риск)": ("https://gov.uz", "Официальный портал государственных услуг Республики Узбекистан."),
    "Сокращённая ссылка (средний риск)": ("https://bit.ly/3x-bonus-info", "Переходите по ссылке, чтобы узнать условия акции."),
    "Фишинговый Telegram-бот (высокий риск)": ("@t3legram_free_stars_verify_bot", "Срочно подтвердите аккаунт, введите код из SMS, чтобы получить бесплатный премиум и подарок!"),
    "Поддельный сайт оплаты (высокий риск)": ("http://payme-verify-login.xyz/card/auth", "Ваш аккаунт будет заблокирован! Введите номер карты и пароль для разблокировки."),
}

if menu == "Главная панель":
    records = list_checks()
    total = len(records)
    high = sum(1 for r in records if r["risk_level"] == "Высокий риск")
    mid = sum(1 for r in records if r["risk_level"] == "Средний риск")
    low = sum(1 for r in records if r["risk_level"] == "Низкий риск")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Всего проверок", total)
    c2.metric("Высокий риск", high)
    c3.metric("Средний риск", mid)
    c4.metric("Низкий риск", low)

    if records:
        df = pd.DataFrame(records)
        col_a, col_b = st.columns(2)
        with col_a:
            fig_pie = px.pie(
                df,
                names="risk_level",
                title="Распределение по уровням риска",
                color="risk_level",
                color_discrete_map={
                    "Низкий риск": "#10B981",
                    "Средний риск": "#F59E0B",
                    "Высокий риск": "#EF4444",
                },
                hole=0.45,
            )
            st.plotly_chart(fig_pie, use_container_width=True)
        with col_b:
            cat_counts = df["category_title"].value_counts().reset_index()
            cat_counts.columns = ["Категория", "Количество"]
            fig_bar = px.bar(
                cat_counts,
                x="Количество",
                y="Категория",
                orientation="h",
                title="Категории проверенных объектов",
                color_discrete_sequence=["#0F766E"],
            )
            st.plotly_chart(fig_bar, use_container_width=True)
    else:
        st.info("История пока пуста. Проверьте сообщение в разделе **«Проверка текста»** или ссылку в разделе **«Проверка ссылок / фишинг»**.")

elif menu == "Проверка текста":
    st.subheader("Анализ публикации (NLP-детектор)")
    sample_choice = st.selectbox("Быстрый выбор тестового примера:", ["Свой текст"] + list(DEMO_SAMPLES.keys()))
    default_text = "" if sample_choice == "Свой текст" else DEMO_SAMPLES[sample_choice]

    source_label = st.text_input("Условная метка источника", value="Демо-пример (не реальный канал)")
    text_input = st.text_area("Введите текст сообщения для анализа:", value=default_text, height=130)

    if st.button("Проверить текст", type="primary"):
        if not text_input.strip():
            st.warning("Введите текст сообщения перед проверкой.")
        else:
            res = detector.analyze(text_input)
            save_check(res, source_label=source_label)

            st.markdown(
                f"<div class='ng-badge' style='background:{res['risk_color']};'>{res['risk_level']}</div>",
                unsafe_allow_html=True,
            )
            st.markdown(f"**Категория:** {res['category_title']}")
            st.markdown(f"**Уверенность модели:** {res['confidence']*100:.1f}% &nbsp;|&nbsp; **Язык:** {res['language']}")
            st.markdown(f"**Режим анализа:** {res['engine']}")

            st.markdown("#### Обоснование оценки")
            for reason in res["reasons"]:
                st.write(f"- {reason}")

            st.info(f"**Рекомендация:** {res['recommendation']}  \n**Статус:** {res['status']}")

            pdf_bytes = build_pdf_report(res, source_label=source_label)
            st.download_button(
                label="Скачать PDF-справку",
                data=pdf_bytes,
                file_name="NARCOGUARD_AI_report.pdf",
                mime="application/pdf",
            )

elif menu == "Проверка ссылок / фишинг":
    st.subheader("Проверка сайтов и Telegram-каналов на фишинг")
    st.caption("Введите ссылку (`https://...`), `@username` Telegram-канала/бота и (по желанию) текст/описание. Проверка идёт локально без перехода по опасной ссылке.")

    phish_choice = st.selectbox("Быстрый выбор примера:", ["Свой адрес"] + list(PHISH_SAMPLES.keys()))
    def_url, def_desc = ("", "") if phish_choice == "Свой адрес" else PHISH_SAMPLES[phish_choice]

    url_input = st.text_input("Ссылка на сайт или @username канала/бота:", value=def_url, placeholder="Например: https://example.com или @my_channel")
    desc_input = st.text_area("Описание канала / текст сообщения со ссылкой (необязательно):", value=def_desc, height=100)

    if st.button("Проверить на фишинг", type="primary"):
        if not url_input.strip() and not desc_input.strip():
            st.warning("Введите ссылку или описание для проверки.")
        else:
            res = analyze_phishing(url_input, desc_input)
            save_check(res, source_label=res["target_type"])

            st.markdown(
                f"<div class='ng-badge' style='background:{res['risk_color']};'>{res['risk_level']} · {res['risk_score']}/100</div>",
                unsafe_allow_html=True,
            )
            st.progress(res["risk_score"] / 100.0)
            st.markdown(f"**Тип объекта:** {res['target_type']}")
            st.markdown(f"**Категория:** {res['category_title']}")
            st.markdown(f"**Режим анализа:** {res['engine']}")

            st.markdown("#### Обнаруженные признаки")
            for reason in res["reasons"]:
                st.write(f"- {reason}")

            st.info(f"**Рекомендация:** {res['recommendation']}  \n**Статус:** {res['status']}")

            pdf_bytes = build_pdf_report(res, source_label=f"Антифишинг ({res['target_type']})")
            st.download_button(
                label="Скачать PDF-справку по фишингу",
                data=pdf_bytes,
                file_name="NARCOGUARD_AI_phishing_report.pdf",
                mime="application/pdf",
            )

elif menu == "История проверок":
    st.subheader("История анализов (текст + фишинг)")
    risk_filter = st.selectbox("Фильтр по уровню риска:", ["Все", "Высокий риск", "Средний риск", "Низкий риск"])
    records = list_checks(risk_filter)
    if records:
        df = pd.DataFrame([{
            "ID": r["id"],
            "Дата": r["created_at"],
            "Тип / Источник": r["source_label"],
            "Уровень риска": r["risk_level"],
            "Категория": r["category_title"],
            "Уверенность": f"{r['confidence']*100:.1f}%",
            "Статус": r["status"],
            "Фрагмент": r["text"][:90] + ("..." if len(r["text"]) > 90 else ""),
        } for r in records])
        st.dataframe(df, use_container_width=True, hide_index=True)

        if st.button("Очистить историю"):
            clear_checks()
            st.rerun()
    else:
        st.info("Записей по выбранному фильтру нет.")

elif menu == "Отчёты PDF":
    st.subheader("Формирование аналитической PDF-справки")
    records = list_checks()
    if not records:
        st.info("Сначала выполните хотя бы одну проверку.")
    else:
        options = {f"#{r['id']} · {r['risk_level']} · {r['text'][:45]}...": r for r in records}
        chosen_key = st.selectbox("Выберите проверку:", list(options.keys()))
        item = options[chosen_key]
        res_for_pdf = {
            "text": item["text"],
            "language": item["language"],
            "category_title": item["category_title"],
            "risk_level": item["risk_level"],
            "risk_color": {"Низкий риск": "#10B981", "Средний риск": "#F59E0B", "Высокий риск": "#EF4444"}.get(item["risk_level"], "#0F766E"),
            "confidence": item["confidence"],
            "reasons": item.get("reasons", []),
            "recommendation": item["recommendation"],
            "status": item["status"],
        }
        pdf_bytes = build_pdf_report(res_for_pdf, source_label=item.get("source_label") or "Демо-пример")
        st.download_button(
            label="Скачать выбранную PDF-справку",
            data=pdf_bytes,
            file_name=f"NARCOGUARD_AI_report_{item['id']}.pdf",
            mime="application/pdf",
        )

elif menu == "О проекте":
    st.subheader("О прототипе NARCOGUARD AI")
    st.markdown("""
    **Цель проекта:** комплексный аналитический инструмент для подразделений МВД:
    1. **NLP-детектор сообщений** — выявление признаков возможного незаконного оборота наркотиков в открытых публикациях.
    2. **Антифишинг-модуль** — локальная проверка веб-сайтов, ссылок и публичных адресов Telegram-каналов/ботов на подмену брендов, опасные домены, сокращатели ссылок и мошеннические призывы.

    **Стек MVP:** Python, Streamlit, Scikit-learn (`TF-IDF + Logistic Regression`), Pandas, Plotly, SQLite, ReportLab.

    **Правовые и этические ограничения:**
    - Прототип не переходит по подозрительным ссылкам и не собирает закрытые чаты.
    - Результат ИИ отражает **признаки риска**, а не обвинение. Решение всегда принимает сотрудник.
    """)
