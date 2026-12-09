import csv
import joblib
import os

from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.metrics import accuracy_score

X = []
y = []

with open("dataset/crop_data.csv", "r", encoding="utf-8-sig") as file:
    reader = csv.DictReader(file, delimiter="\t")

    for row in reader:
        X.append([
            float(row["N"]),
            float(row["P"]),
            float(row["K"]),
            float(row["temperature"]),
            float(row["humidity"]),
            float(row["ph"]),
            float(row["rainfall"])
        ])
        y.append(row["label"].strip())

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

models = {
    "random_forest": RandomForestClassifier(
        n_estimators=200, random_state=42
    ),
    "decision_tree": DecisionTreeClassifier(random_state=42),
    "knn": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)),
    "gradient_boosting": GradientBoostingClassifier(random_state=42)
}

os.makedirs("model", exist_ok=True)

for name, model in models.items():
    model.fit(X_train, y_train)

    predictions = model.predict(X_test)
    accuracy = accuracy_score(y_test, predictions)

    joblib.dump(model, f"model/{name}.pkl")

    print(f"{name}: {accuracy * 100:.2f}%")

print("\nAll four models trained successfully!")
