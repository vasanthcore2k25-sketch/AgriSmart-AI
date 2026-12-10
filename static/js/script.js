"use strict";

document.addEventListener("DOMContentLoaded", () => {

    // =====================================
    // 1. HTML ELEMENTS
    // =====================================

    const districtSelect = document.getElementById("district");

    // Weather elements
    const temperatureElement = document.getElementById("temperature");
    const humidityElement = document.getElementById("humidity");
    const rainfallElement = document.getElementById("rainfall");
    const weatherStatus = document.getElementById("weather-status");

    // Soil input elements
    const nitrogenInput = document.getElementById("nitrogen");
    const phosphorusInput = document.getElementById("phosphorus");
    const potassiumInput = document.getElementById("potassium");
    const phInput = document.getElementById("ph");
    const rainfallInput = document.getElementById("soil-rainfall");

    // Prediction elements
    const predictButton = document.getElementById("recommend-btn");
    const resultContainer = document.getElementById("prediction-result");


    // =====================================
    // 2. WEATHER VARIABLES
    // =====================================

    let weatherTemperature = null;
    let weatherHumidity = null;
    let weatherRequestNumber = 0;


    // =====================================
    // 3. DISTRICT CHANGE EVENT
    // =====================================

    districtSelect.addEventListener("change", () => {

        loadWeather(districtSelect.value);

    });


    // =====================================
    // 4. LOAD WEATHER INFORMATION
    // =====================================

    async function loadWeather(district) {

        const requestNumber = ++weatherRequestNumber;

        weatherTemperature = null;
        weatherHumidity = null;

        temperatureElement.textContent = "-- °C";
        humidityElement.textContent = "-- %";
        rainfallElement.textContent = "-- mm";

        if (!district) {

            weatherStatus.textContent =
                "Select a district to load weather information.";

            return;
        }

        weatherStatus.textContent = "Loading weather...";

        try {

            const response = await fetch(
                `/weather/${encodeURIComponent(district)}`
            );

            const data = await response.json();

            // Ignore older requests
            if (requestNumber !== weatherRequestNumber) {
                return;
            }

            if (!response.ok || !data.success) {

                throw new Error(
                    data.error || "Unable to load weather."
                );

            }

            const temperature = Number(data.temperature);
            const humidity = Number(data.humidity);

            if (
                !Number.isFinite(temperature) ||
                !Number.isFinite(humidity)
            ) {

                throw new Error("Invalid weather information received.");

            }

            // Save weather values for prediction
            weatherTemperature = temperature;
            weatherHumidity = humidity;

            // Display temperature
            temperatureElement.textContent =
                `${temperature} °C`;

            // Display humidity
            humidityElement.textContent =
                `${humidity} %`;

            // Display current rainfall
            rainfallElement.textContent =
                data.rainfall != null
                    ? `${data.rainfall} mm`
                    : "-- mm";

            weatherStatus.textContent =
                `Weather updated successfully for ${district}.`;

            if (data.cached) {

                weatherStatus.textContent +=
                    " Showing previously saved weather data.";

            }

            console.log("Weather Loaded:", data);

        } catch (error) {

            if (requestNumber !== weatherRequestNumber) {
                return;
            }

            console.error("Weather Error:", error);

            weatherTemperature = null;
            weatherHumidity = null;

            weatherStatus.textContent =
                error.message || "Unable to load weather.";

        }

    }


    // =====================================
    // 5. VALIDATE SOIL INPUTS
    // =====================================

    function getSoilInputs() {

        const inputFields = {

            nitrogen: nitrogenInput.value,
            phosphorus: phosphorusInput.value,
            potassium: potassiumInput.value,
            ph: phInput.value,
            rainfall: rainfallInput.value

        };

        // Check empty values
        for (const [name, value] of Object.entries(inputFields)) {

            if (value.trim() === "") {

                throw new Error(
                    `Please enter ${name} value.`
                );

            }

        }

        // Convert to numbers
        const N = Number(inputFields.nitrogen);
        const P = Number(inputFields.phosphorus);
        const K = Number(inputFields.potassium);
        const ph = Number(inputFields.ph);
        const rainfall = Number(inputFields.rainfall);

        const values = [N, P, K, ph, rainfall];

        // Check valid numbers
        if (!values.every(Number.isFinite)) {

            throw new Error(
                "Please enter valid numeric values."
            );

        }

        // Check negative values
        if (values.some(value => value < 0)) {

            throw new Error(
                "Values cannot be negative."
            );

        }

        // Soil pH validation
        if (ph > 14) {

            throw new Error(
                "Soil pH must be between 0 and 14."
            );

        }

        // Rainfall validation: 0 to 298.56
        if (rainfall < 0 || rainfall > 298.56) {

            throw new Error(
                "Rainfall must be between 0 and 298.56 mm."
            );

        }

        // Check district
        if (!districtSelect.value) {

            throw new Error(
                "Please select a district."
            );

        }

        // Check weather availability
        if (
            weatherTemperature === null ||
            weatherHumidity === null
        ) {

            throw new Error(
                "Please load district weather information first."
            );

        }

        // Return Flask API input
        return {

            N: N,
            P: P,
            K: K,

            temperature: weatherTemperature,
            humidity: weatherHumidity,

            ph: ph,
            rainfall: rainfall,

            district: districtSelect.value

        };

    }


    // =====================================
    // 6. CROP PREDICTION BUTTON
    // =====================================

    predictButton.addEventListener("click", async () => {

        try {

            // Validate inputs
            const inputData = getSoilInputs();

            predictButton.disabled = true;

            predictButton.textContent = "Predicting...";

            resultContainer.innerHTML = "";

            const loadingMessage = document.createElement("p");

            loadingMessage.textContent =
                "Analyzing soil and weather data...";

            resultContainer.appendChild(loadingMessage);


            // Send data to Flask
            const response = await fetch("/predict", {

                method: "POST",

                headers: {

                    "Content-Type": "application/json"

                },

                body: JSON.stringify(inputData)

            });

            const result = await response.json();

            if (!response.ok || !result.success) {

                throw new Error(
                    result.error || "Crop prediction failed."
                );

            }

            console.log("Prediction Result:", result);

            displayPrediction(result);

            // Scroll to result
            document.getElementById("result").scrollIntoView({

                behavior: "smooth"

            });

        } catch (error) {

            console.error("Prediction Error:", error);

            resultContainer.innerHTML = "";

            const errorMessage = document.createElement("p");

            errorMessage.textContent = error.message;

            resultContainer.appendChild(errorMessage);

        } finally {

            predictButton.disabled = false;

            predictButton.textContent =
                "Recommend Best Crop";

        }

    });


    // =====================================
    // 7. DISPLAY PREDICTION RESULT
    // =====================================

    function displayPrediction(result) {

        resultContainer.innerHTML = "";


        // Final recommended crop
        const heading = document.createElement("h3");

        heading.textContent =
            `🌱 Recommended Crop: ${result.final_recommendation}`;

        resultContainer.appendChild(heading);


        // Model agreement
        const agreement = document.createElement("p");

        agreement.textContent =
            `Model Agreement: ${result.agreement}%`;

        resultContainer.appendChild(agreement);


        // Ensemble voting
        const voting = document.createElement("p");

        voting.textContent =
            `Ensemble Voting: ${result.votes} / ${result.total_models} Models`;

        resultContainer.appendChild(voting);


        // Individual model predictions
        const modelHeading = document.createElement("h3");

        modelHeading.textContent =
            "🤖 Individual Model Predictions";

        resultContainer.appendChild(modelHeading);


        const modelList = document.createElement("ul");

        Object.entries(result.predictions || {}).forEach(
            ([model, crop]) => {

                const item = document.createElement("li");

                item.textContent = `${model}: ${crop}`;

                modelList.appendChild(item);

            }
        );

        resultContainer.appendChild(modelList);


        // Top 5 crop recommendations
        const topHeading = document.createElement("h3");

        topHeading.textContent =
            "🏆 Top 5 Crop Recommendations";

        resultContainer.appendChild(topHeading);


        const topList = document.createElement("ol");

        (result.top_crops || []).forEach(crop => {

            const item = document.createElement("li");

            item.textContent =
                `${crop.crop} - ${crop.probability}%`;

            topList.appendChild(item);

        });

        resultContainer.appendChild(topList);

    }


    console.log("AgriSmart AI JavaScript Loaded Successfully.");

});
