import os
import joblib
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report

# Load dataset
df = pd.read_csv(
    "dataset/crop_data.csv",
    sep="\t",
    encoding="utf-8-sig"
)

X = df.drop("label", axis=1)
y = df["label"]

# Same testing split used during training
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

models = {
    "Random Forest": "random_forest.pkl",
    "Decision Tree": "decision_tree.pkl",
    "KNN": "knn.pkl",
    "Gradient Boosting": "gradient_boosting.pkl"
}

print("\n===== AGRISMART AI MODEL TESTING =====")

for name, filename in models.items():

    path = os.path.join("model", filename)

    if not os.path.exists(path):
        print(f"\n{name}: Model file not found!")
        continue

    model = joblib.load(path)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    print("\n------------------------------")
    print("MODEL:", name)
    print("ACCURACY:", round(accuracy * 100, 2), "%")

    print("\nCLASSIFICATION REPORT:")
    print(classification_report(
        y_test,
        predictions,
        zero_division=0
    ))

print("\n===== TESTING COMPLETED =====")
