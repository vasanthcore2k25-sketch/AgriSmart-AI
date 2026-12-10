"use strict";

document.addEventListener("DOMContentLoaded", () => {

    const districtSelect = document.getElementById("district");

    const temperatureElement = document.getElementById("temperature");
    const humidityElement = document.getElementById("humidity");
    const rainfallElement = document.getElementById("rainfall");

    const forecastContainer = document.getElementById("forecast-info");

    const nitrogenInput = document.getElementById("nitrogen");
    const phosphorusInput = document.getElementById("phosphorus");
    const potassiumInput = document.getElementById("potassium");
    const phInput = document.getElementById("ph");
    const soilRainfallInput = document.getElementById("soil-rainfall");

    const predictButton = document.getElementById("recommend-btn");
    const resultContainer = document.getElementById("prediction-result");

    // Soil report elements
    const reportFileInput = document.getElementById("soil-report-file");
    const uploadReportButton = document.getElementById("upload-report-btn");
    const reportResult = document.getElementById("soil-report-result");

    let currentWeather = null;

    // API REQUEST
    async function fetchAPI(url, options = {}) {

        const response = await fetch(url, options);

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error("Invalid server response");
        }

        if (!response.ok || data.success === false) {
            throw new Error(data.error || "API request failed");
        }

        return data;
    }

    // LOAD DISTRICTS
    async function loadDistricts() {

        try {

            const data = await fetchAPI("/districts");

            districtSelect.innerHTML =
                '<option value="">Select District</option>';

            data.districts.forEach(district => {

                const option = document.createElement("option");

                option.value = district;
                option.textContent = district;

                districtSelect.appendChild(option);

            });

        } catch (error) {

            console.error("District Error:", error);

            districtSelect.innerHTML =
                '<option value="">Unable to load districts</option>';

        }
    }

    // WEATHER DISPLAY
    function displayWeather(data) {

        currentWeather = data;

        temperatureElement.textContent =
            `${data.temperature} °C`;

        humidityElement.textContent =
            `${data.humidity} %`;

        rainfallElement.textContent =
            `${data.rainfall} mm`;

        displayForecast(data.forecast);
    }

    // FORECAST DISPLAY
    function displayForecast(forecast) {

        forecastContainer.replaceChildren();

        if (!forecast || !forecast.time) {

            forecastContainer.textContent =
                "Forecast unavailable";

            return;
        }

        const heading = document.createElement("h3");
        heading.textContent = "7 Days Weather Forecast";

        const grid = document.createElement("div");
        grid.className = "forecast-grid";

        forecast.time.forEach((date, index) => {

            const card = document.createElement("div");
            card.className = "forecast-card";

            const day = document.createElement("h4");

            day.textContent = new Date(
                date + "T12:00:00"
            ).toLocaleDateString("en-IN", {
                weekday: "short",
                day: "numeric",
                month: "short"
            });

            const maxTemp =
                forecast.temperature_2m_max?.[index];

            const minTemp =
                forecast.temperature_2m_min?.[index];

            const rain =
                forecast.precipitation_sum?.[index];

            const temperature = document.createElement("p");

            temperature.textContent =
                `Temperature: ${minTemp ?? "--"}°C - ${maxTemp ?? "--"}°C`;

            const rainfall = document.createElement("p");

            rainfall.textContent =
                `Rainfall: ${rain ?? "--"} mm`;

            card.append(day, temperature, rainfall);

            grid.appendChild(card);

        });

        forecastContainer.append(heading, grid);
    }

    // LOAD WEATHER
    async function loadWeather(district) {

        currentWeather = null;

        if (!district) return;

        temperatureElement.textContent = "Loading...";
        humidityElement.textContent = "Loading...";
        rainfallElement.textContent = "Loading...";

        forecastContainer.textContent = "Loading forecast...";

        try {

            const data = await fetchAPI(
                `/weather/${encodeURIComponent(district)}`
            );

            displayWeather(data);

        } catch (error) {

            console.error("Weather Error:", error);

            temperatureElement.textContent = "-- °C";
            humidityElement.textContent = "-- %";
            rainfallElement.textContent = "-- mm";

            forecastContainer.textContent =
                "Unable to load weather.";

        }
    }

    // DISTRICT CHANGE
    districtSelect.addEventListener("change", () => {

        resultContainer.replaceChildren();

        loadWeather(districtSelect.value);

    });

    // SOIL INPUT VALIDATION
    function getSoilInputs() {

        const inputs = [
            [nitrogenInput, "Nitrogen"],
            [phosphorusInput, "Phosphorus"],
            [potassiumInput, "Potassium"],
            [phInput, "Soil pH"],
            [soilRainfallInput, "Rainfall"]
        ];

        const values = {};

        for (const [element, name] of inputs) {

            if (element.value.trim() === "") {
                throw new Error(`Enter ${name}`);
            }

            const value = Number(element.value);

            if (!Number.isFinite(value) || value < 0) {
                throw new Error(`Invalid ${name}`);
            }

            values[name] = value;
        }

        if (values["Soil pH"] > 14) {
            throw new Error("Soil pH must be between 0 and 14");
        }

        if (!currentWeather) {
            throw new Error("Please select a district first");
        }

        const rainfall = values["Rainfall"];

        if (rainfall < 20.21 || rainfall > 298.56) {
            throw new Error(
                "Rainfall must be between 20.21 and 298.56 mm"
            );
        }

        return {

            district: districtSelect.value,

            N: values.Nitrogen,
            P: values.Phosphorus,
            K: values.Potassium,

            temperature: Number(currentWeather.temperature),

            humidity: Number(currentWeather.humidity),

            ph: values["Soil pH"],

            rainfall: rainfall

        };
    }

    // CREATE ELEMENT
    function createElement(tag, className, text) {

        const element = document.createElement(tag);

        if (className) {
            element.className = className;
        }

        if (text !== undefined) {
            element.textContent = text;
        }

        return element;
    }

    // DISPLAY TOP 5 CROPS
    function displayTopCrops(crops) {

        const section = createElement(
            "div",
            "top-crops-section"
        );

        const heading = createElement(
            "h3",
            "",
            "🏆 Top 5 Recommended Crops"
        );

        section.appendChild(heading);

        if (!Array.isArray(crops) || crops.length === 0) {

            section.appendChild(
                createElement("p", "", "Crop probabilities unavailable")
            );

            return section;
        }

        crops.forEach((item, index) => {

            const card = createElement(
                "div",
                "crop-probability-card"
            );

            const name = createElement(
                "h4",
                "",
                `${index + 1}. ${item.crop}`
            );

            const percentage = Number(item.probability);

            const percentText = createElement(
                "p",
                "crop-percentage",
                `${percentage.toFixed(2)}%`
            );

            const progress = createElement(
                "div",
                "probability-track"
            );

            const bar = createElement(
                "div",
                "probability-fill"
            );

            bar.style.width =
                `${Math.max(0, Math.min(100, percentage))}%`;

            progress.appendChild(bar);

            card.append(name, percentText, progress);

            section.appendChild(card);

        });

        return section;
    }

    // DISPLAY PREDICTION
    function displayPrediction(data) {

        resultContainer.replaceChildren();

        resultContainer.className = "prediction-success";

        const heading = createElement(
            "h3",
            "",
            "🤖 AI Crop Prediction Result"
        );

        const district = createElement(
            "p",
            "",
            `District: ${data.district}`
        );

        const recommendedHeading = createElement(
            "h3",
            "",
            "Recommended Crop"
        );

        const crop = createElement(
            "h2",
            "final-crop",
            `🌱 ${data.final_recommendation}`
        );

        const votes = createElement(
            "p",
            "model-agreement",
            `Model Agreement: ${data.votes}/${data.total_models} (${data.agreement}%)`
        );

        const topCrops = displayTopCrops(data.top_crops);

        const modelHeading = createElement(
            "h3",
            "",
            "Individual Model Results"
        );

        const list = document.createElement("ul");

        Object.entries(data.predictions).forEach(
            ([model, prediction]) => {

                const item = document.createElement("li");

                item.textContent = `${model}: ${prediction}`;

                list.appendChild(item);

            }
        );

        resultContainer.append(
            heading,
            district,
            recommendedHeading,
            crop,
            votes,
            topCrops,
            modelHeading,
            list
        );
    }

    // PREDICT CROP
    async function predictCrop() {

        try {

            const inputData = getSoilInputs();

            predictButton.disabled = true;
            predictButton.textContent = "Analyzing...";

            resultContainer.className = "";

            resultContainer.textContent =
                "AI is analyzing soil and weather data...";

            const data = await fetchAPI("/predict", {

                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(inputData)

            });

            displayPrediction(data);

        } catch (error) {

            console.error("Prediction Error:", error);

            resultContainer.className = "prediction-error";

            resultContainer.textContent = error.message;

        } finally {

            predictButton.disabled = false;

            predictButton.textContent =
                "Recommend Best Crop";

        }
    }

    // SOIL REPORT UPLOAD
    async function uploadSoilReport() {

        try {

            const file = reportFileInput.files[0];

            if (!file) {
                throw new Error("Please select a soil report");
            }

            const allowedTypes = [
                "application/pdf",
                "image/jpeg",
                "image/png"
            ];

            if (!allowedTypes.includes(file.type)) {
                throw new Error(
                    "Only PDF, JPG and PNG files are allowed"
                );
            }

            if (file.size > 10 * 1024 * 1024) {
                throw new Error(
                    "Maximum file size is 10 MB"
                );
            }

            const formData = new FormData();

            formData.append("soil_report", file);

            uploadReportButton.disabled = true;

            uploadReportButton.textContent = "Uploading...";

            reportResult.className = "";

            reportResult.textContent =
                "Uploading soil testing report...";

            const data = await fetchAPI(
                "/upload-soil-report",
                {
                    method: "POST",
                    body: formData
                }
            );

            reportResult.className = "prediction-success";

            reportResult.replaceChildren();

            const successHeading = createElement(
                "h3",
                "",
                "✅ Soil Report Uploaded Successfully"
            );

            const filename = createElement(
                "p",
                "",
                `File: ${data.filename}`
            );

            const status = createElement(
                "p",
                "",
                `Status: ${data.status}`
            );

            const message = createElement(
                "p",
                "",
                data.next_step
            );

            reportResult.append(
                successHeading,
                filename,
                status,
                message
            );

        } catch (error) {

            console.error("Upload Error:", error);

            reportResult.className = "prediction-error";

            reportResult.textContent = error.message;

        } finally {

            uploadReportButton.disabled = false;

            uploadReportButton.textContent =
                "Upload Soil Report";

        }
    }

    // BUTTON EVENTS
    predictButton.addEventListener("click", predictCrop);

    uploadReportButton.addEventListener(
        "click",
        uploadSoilReport
    );

    // INITIALIZE
    loadDistricts();

});
