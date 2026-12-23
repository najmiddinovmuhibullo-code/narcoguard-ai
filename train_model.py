"""
Обучение базового NLP-классификатора NARCOGUARD AI (TF-IDF + Logistic Regression).
Используются только искусственные учебные тексты из dataset.csv.
"""
import pickle
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, accuracy_score
from sklearn.pipeline import Pipeline


def train_and_save(data_path: str = "dataset.csv", model_path: str = "model.pkl") -> dict:
    df = pd.read_csv(data_path)
    X = df["text"].astype(str)
    y = df["label"].astype(str)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=42, stratify=y
    )

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            min_df=1,
            sublinear_tf=True,
        )),
        ("clf", LogisticRegression(
            max_iter=1000,
            C=2.5,
            class_weight="balanced",
            random_state=42,
        )),
    ])

    pipeline.fit(X_train, y_train)
    preds = pipeline.predict(X_test)
    acc = accuracy_score(y_test, preds)
    report_str = classification_report(y_test, preds, zero_division=0)

    # Переобучаем на всём учебном наборе для более стабильной демонстрации
    pipeline.fit(X, y)

    with open(model_path, "wb") as f:
        pickle.dump(pipeline, f)

    print(f"Модель обучена и сохранена в {model_path}")
    print(f"Точность на отложенной выборке (25%): {acc:.2%}")
    print("\nОтчёт классификации:\n", report_str)

    return {"accuracy": acc, "report": report_str, "samples": len(df)}


if __name__ == "__main__":
    train_and_save()
