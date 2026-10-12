import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from shared.features import NUMERIC_FEATURES, CATEGORICAL_FEATURES


def build_pipeline() -> Pipeline:
    preprocessor = ColumnTransformer(
        transformers=[
            ("numeric", StandardScaler(), NUMERIC_FEATURES),
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                CATEGORICAL_FEATURES,
            ),
        ]
    )

    classifier = LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=42,
    )

    return Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", classifier),
        ]
    )


def evaluate(model: Pipeline, x_test: pd.DataFrame, y_test: pd.Series, threshold: float = 0.5) -> dict[str, float]:
    y_prob = model.predict_proba(x_test)[:, 1]
    y_pred = (y_prob >= threshold).astype(int)

    metrics = {
        "accuracy": accuracy_score(y_test, y_pred),
        "precision": precision_score(y_test, y_pred, zero_division=0),
        "recall": recall_score(y_test, y_pred, zero_division=0),
        "f1": f1_score(y_test, y_pred, zero_division=0),
        "average_precision": average_precision_score(y_test, y_prob),
    }

    if y_test.nunique() > 1:
        metrics["roc_auc"] = roc_auc_score(y_test, y_prob)

    return metrics


def chronological_split(df):
    ordered = df.sort_values(["event_time", "event_id"]).reset_index(drop=True)
    cutoff = ordered.iloc[int(len(ordered) * 0.8)]["event_time"]
    train, test = ordered[ordered.event_time < cutoff], ordered[ordered.event_time >= cutoff]
    if train.empty or test.empty or train.label.nunique() != 2 or test.label.nunique() != 2:
        raise ValueError("Chronological train and holdout must both contain success and failure labels")
    return train, test


