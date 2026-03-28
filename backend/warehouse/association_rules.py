"""
association_rules.py
FP-Growth frequent itemset mining on warehouse order history.
"""

import pandas as pd
import os
from mlxtend.preprocessing import TransactionEncoder
from mlxtend.frequent_patterns import fpgrowth, association_rules

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "warehouse_orders.csv")


def load_transactions() -> list[list[str]]:
    df = pd.read_csv(DATA_PATH)
    return [row.strip().split("|") for row in df["items"]]


def run_fpgrowth(min_support: float = 0.05, min_confidence: float = 0.4):
    transactions = load_transactions()

    te = TransactionEncoder()
    te_array = te.fit(transactions).transform(transactions)
    df_encoded = pd.DataFrame(te_array, columns=te.columns_)

    frequent_itemsets = fpgrowth(df_encoded, min_support=min_support, use_colnames=True)
    if frequent_itemsets.empty:
        return {"frequent_itemsets": [], "rules": []}

    rules = association_rules(frequent_itemsets, metric="confidence", min_threshold=min_confidence)
    rules = rules.sort_values("lift", ascending=False)

    # Serialize for JSON response
    rules_out = []
    for _, r in rules.iterrows():
        rules_out.append({
            "antecedents": list(r["antecedents"]),
            "consequents": list(r["consequents"]),
            "support": round(float(r["support"]), 4),
            "confidence": round(float(r["confidence"]), 4),
            "lift": round(float(r["lift"]), 4),
        })

    itemsets_out = []
    for _, row in frequent_itemsets.iterrows():
        itemsets_out.append({
            "itemset": list(row["itemsets"]),
            "support": round(float(row["support"]), 4),
        })

    return {
        "frequent_itemsets": itemsets_out[:50],
        "rules": rules_out[:30],
        "total_transactions": len(transactions),
    }
