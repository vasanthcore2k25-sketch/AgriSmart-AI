from flask import Flask, render_template, request, jsonify
from weather import get_weather, DISTRICTS
from collections import Counter
import joblib
import os
import math

app = Flask(__name__)

# Project directory
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(BASE_DIR, "model")

# Four ML models
model_files = {
    "Random Forest": "random_forest.pkl",
    "Decision Tree": "decision_tree.pkl",
    "KNN": "knn.pkl",
    "Gradient Boosting": "gradient_boosting.pkl"
}

models = {}

# Load ML models
for name, filename in model_files.items():

    path = os.path.join(MODEL_DIR, filename)

    if os.path.exists(path):
        try:
            models[name] = joblib.load(path)
            print(f"{name}: Loaded Successfully")

        except Exception as error:
            print(f"{name}: Loading Error - {error}")

    else:
        print(f"Missing Model: {path}")

print("--------------------------------")
print("Loaded Models:", list(models.keys()))
print("--------------------------------")


# Home page
@app.route("/")
def home():
    return render_template("index.html")


# District API
@app.route("/districts")
def districts():

    return jsonify({
        "success": True,
        "districts": list(DISTRICTS.keys())
    })


# Weather API
@app.route("/weather/<district>")
def district_weather(district):

    try:

        if district not in DISTRICTS:
            return jsonify({
                "success": False,
                "error": "District not found"
            }), 400

        result = get_weather(district)

        if not result.get("success", False):

            print("WEATHER API ERROR:", result.get("error"))

            return jsonify({
                "success": False,
                "error": result.get("error", "Weather unavailable")
            }), 503

        print("Weather Loaded Successfully:", district)

        return jsonify(result)

    except Exception as error:

        print("WEATHER SERVER ERROR:", repr(error))

        return jsonify({
            "success": False,
            "error": "Unable to fetch weather"
        }), 500


# Crop prediction API
@app.route("/predict", methods=["POST"])
def predict():

    try:

        if not models:
            raise ValueError("No ML models loaded")

        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            raise ValueError("Invalid input data")

        required_fields = [
            "N",
            "P",
            "K",
            "temperature",
            "humidity",
            "ph",
            "rainfall"
        ]

        values = []

        # Input validation
        for field in required_fields:

            if field not in data:
                raise ValueError(f"Missing input: {field}")

            try:
                value = float(data[field])

            except (ValueError, TypeError):
                raise ValueError(f"Invalid value: {field}")

            if not math.isfinite(value):
                raise ValueError(f"Invalid number: {field}")

            if value < 0:
                raise ValueError(f"{field} cannot be negative")

            values.append(value)

        # Soil pH validation
        if not 0 <= values[5] <= 14:
            raise ValueError(
                "Soil pH must be between 0 and 14"
            )

        # Rainfall validation: 0 to 298.56
        if not 0 <= values[6] <= 298.56:
            raise ValueError(
                "Rainfall must be between 0 and 298.56 mm"
            )

        # District validation
        district = data.get("district", "")

        if district and district not in DISTRICTS:
            raise ValueError("Invalid district")

        input_values = [values]

        print("\n------------------------------")
        print("CROP PREDICTION")
        print("------------------------------")
        print("District:", district or "Manual Input")

        # Individual model predictions
        predictions = {}
        model_probabilities = {}

        for name, model in models.items():

            result = model.predict(input_values)[0]

            predictions[name] = str(result)

            if hasattr(model, "predict_proba"):

                probabilities = model.predict_proba(
                    input_values
                )[0]

                model_probabilities[name] = {
                    str(crop): float(probability)
                    for crop, probability in zip(
                        model.classes_,
                        probabilities
                    )
                }

        if not predictions:
            raise ValueError("Prediction unavailable")

        # Ensemble voting
        crop_counts = Counter(predictions.values())

        final_crop, votes = crop_counts.most_common(1)[0]

        # Average probabilities
        average_probabilities = {}

        if model_probabilities:

            all_crops = set()

            for probabilities in model_probabilities.values():
                all_crops.update(probabilities.keys())

            for crop in all_crops:

                scores = [
                    probabilities.get(crop, 0.0)
                    for probabilities in model_probabilities.values()
                ]

                average_probabilities[crop] = (
                    sum(scores) / len(scores)
                )

        # Top 5 crops
        if average_probabilities:

            sorted_crops = sorted(
                average_probabilities.items(),
                key=lambda item: item[1],
                reverse=True
            )[:5]

            top_crops = [
                {
                    "crop": crop,
                    "probability": round(score * 100, 2)
                }
                for crop, score in sorted_crops
            ]

        else:
            top_crops = []

        # Ensure final crop appears in Top 5
        if final_crop not in [
            item["crop"] for item in top_crops
        ]:

            final_score = average_probabilities.get(
                final_crop, 0.0
            )

            final_item = {
                "crop": final_crop,
                "probability": round(final_score * 100, 2)
            }

            if len(top_crops) >= 5:
                top_crops[-1] = final_item
            else:
                top_crops.append(final_item)

            top_crops.sort(
                key=lambda item: item["probability"],
                reverse=True
            )

        # Model agreement
        agreement = round(
            (votes / len(predictions)) * 100,
            2
        )

        # Terminal output
        print("\nMODEL PREDICTIONS")

        for name, crop in predictions.items():
            print(name, ":", crop)

        print("\nENSEMBLE VOTING")

        for crop, count in crop_counts.items():
            print(crop, ":", count, "votes")

        print("\nTOP 5 CROPS")

        for crop in top_crops:
            print(
                crop["crop"],
                ":",
                crop["probability"],
                "%"
            )

        print("\nFinal Recommendation:", final_crop)
        print("Model Agreement:", agreement, "%")
        print("------------------------------")

        return jsonify({

            "success": True,
            "district": district,
            "predictions": predictions,
            "final_recommendation": final_crop,
            "votes": votes,
            "total_models": len(predictions),
            "agreement": agreement,
            "vote_counts": dict(crop_counts),
            "selected_model": "Ensemble Voting",
            "top_crops": top_crops

        })

    except ValueError as error:

        print("Input Error:", error)

        return jsonify({
            "success": False,
            "error": str(error)
        }), 400

    except Exception as error:

        print("Prediction Error:", repr(error))

        return jsonify({
            "success": False,
            "error": "Prediction failed. Check server logs."
        }), 500


# Run Flask application
if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 5000)),
        debug=False
    )
