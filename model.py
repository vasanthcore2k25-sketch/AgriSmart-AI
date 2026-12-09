import csv
import os
import joblib
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score

# 1. Load Dataset
X = []
y = []

with open("dataset/crop_data.csv", "r", newline="") as file:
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

X = np.array(X)
y = np.array(y)

print("Total Records:", len(X))
print("Total Crops:", len(set(y)))

# 2. Split Dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# 3. Four ML Models
models = {
    "Random Forest": RandomForestClassifier(
        n_estimators=200,
        random_state=42
    ),

    "Decision Tree": DecisionTreeClassifier(
        random_state=42
    ),

    "KNN": make_pipeline(
        StandardScaler(),
        KNeighborsClassifier(n_neighbors=5)
    ),

    "Gradient Boosting": GradientBoostingClassifier(
        random_state=42
    )
}

# 4. Train and Evaluate
os.makedirs("models", exist_ok=True)

for name, model in models.items():

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    print("--------------------------------")
    print("Model:", name)
    print("Accuracy:", round(accuracy * 100, 2), "%")

    filename = name.lower().replace(" ", "_") + ".pkl"

    joblib.dump(model, "models/" + filename)

# 5. Save Models
print("--------------------------------")
print("All Four Models Training Completed!")
print("All Models Saved Successfully!")
print("Dataset Training Finished!")
