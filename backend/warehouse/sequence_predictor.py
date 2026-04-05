"""
sequence_predictor.py
Trains a Random Forest classifier to predict the next best item to pick
given the current contents of the cart.
"""

import pandas as pd
import numpy as np
import os
import pickle

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import MultiLabelBinarizer
from sklearn.metrics import accuracy_score
from data_registry import (
    SEQUENCE_MLB_PATH,
    SEQUENCE_MODEL_PATH,
    ensure_file,
    warehouse_orders_path,
)

MODEL_PATH = SEQUENCE_MODEL_PATH
MLB_PATH = SEQUENCE_MLB_PATH


def _load_sequences() -> list[list[str]]:
    df = pd.read_csv(ensure_file(warehouse_orders_path(), "Warehouse orders dataset"))
    return [row.strip().split("|") for row in df["items"]]


def _build_training_pairs(sequences):
    """
    For each order [A, B, C, D], produce training samples:
      X = one-hot of current cart, y = next item label
    """
    X_raw, y_raw = [], []
    for seq in sequences:
        for i in range(1, len(seq)):
            current_cart = seq[:i]
            next_item = seq[i]
            X_raw.append(current_cart)
            y_raw.append(next_item)
    return X_raw, y_raw


def train_model():
    sequences = _load_sequences()
    X_raw, y_raw = _build_training_pairs(sequences)

    mlb = MultiLabelBinarizer()
    X = mlb.fit_transform(X_raw)
    y = np.array(y_raw)

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    clf = RandomForestClassifier(n_estimators=100, random_state=42, n_jobs=1)
    clf.fit(X_train, y_train)

    acc = accuracy_score(y_test, clf.predict(X_test))

    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(clf, f)
    with open(MLB_PATH, "wb") as f:
        pickle.dump(mlb, f)

    return {"accuracy": round(acc, 4), "num_training_samples": len(X_train)}


def predict_next(current_cart: list[str]) -> list[dict]:
    """Given current cart items, predict next best picks (top-5)."""
    if not os.path.exists(MODEL_PATH):
        train_model()
    ensure_file(MODEL_PATH, "Sequence model artifact")
    ensure_file(MLB_PATH, "Sequence encoder artifact")

    with open(MODEL_PATH, "rb") as f:
        clf = pickle.load(f)
    with open(MLB_PATH, "rb") as f:
        mlb = pickle.load(f)

    # Encode cart
    X = mlb.transform([current_cart])
    proba = clf.predict_proba(X)[0]
    classes = clf.classes_

    # Get top 5 predictions (excluding already-in-cart)
    top_idx = np.argsort(proba)[::-1]
    results = []
    for idx in top_idx:
        item = str(classes[idx])
        if item not in current_cart:
            results.append({"item": item, "probability": round(float(proba[idx]), 4)})
        if len(results) == 5:
            break
    return results
