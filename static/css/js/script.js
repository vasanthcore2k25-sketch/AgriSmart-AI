document.addEventListener("DOMContentLoaded", function () {

    const form = document.querySelector("form");
    const district = document.getElementById("district");
    const weatherInfo = document.getElementById("weather-info");

    // DISTRICT WEATHER CONNECTION

    district.addEventListener("change", async function () {

        const selectedDistrict = district.value;

        if (!selectedDistrict) {
            weatherInfo.innerHTML = "";
            return;
        }

        weatherInfo.innerHTML = "Loading Weather Data...";

        try {

            const response = await fetch(
                "/weather/" + encodeURIComponent(selectedDistrict)
            );
            console.log("Weather API called");

console.log("Weather Data:", weather);

            const weather = await response.json();

            if (!response.ok || weather.error) {
                throw new Error(weather.error || "Weather unavailable");
            }

            document.getElementById("temperature").value =
                weather.temperature;

            document.getElementById("humidity").value =
                weather.humidity;

            document.getElementById("rainfall").value =
                weather.rainfall;

            let output = `
                <h3>Weather Details - ${weather.district}</h3>
                <p>Temperature: ${weather.temperature} °C</p>
                <p>Humidity: ${weather.humidity}%</p>
                <p>Rainfall: ${weather.rainfall} mm</p>
                <h3>7 Days Weather Forecast</h3>
            `;

            const forecast = weather.forecast;

            for (let i = 0; i < forecast.time.length; i++) {

                output += `
                    <p>
                        ${forecast.time[i]} |
                        Max: ${forecast.temperature_2m_max[i]} °C |
                        Min: ${forecast.temperature_2m_min[i]} °C |
                        Rain: ${forecast.precipitation_sum[i]} mm
                    </p>
                `;
            }

            weatherInfo.innerHTML = output;

        } catch (error) {

            weatherInfo.innerHTML =
                "Weather Error: " + error.message;

        }

    });


    // AI CROP RECOMMENDATION

    form.addEventListener("submit", async function (event) {

        event.preventDefault();

        const formData = new FormData(form);
        const data = Object.fromEntries(formData.entries());

        const button = form.querySelector("button");

        button.innerText = "Processing...";
        button.disabled = true;

        try {

            const response = await fetch("/predict", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(data)
            });

            const result = await response.json();

            if (!response.ok || !result.success) {
                throw new Error(result.error || "Prediction failed");
            }

           let output = "<h2>Crop Recommendations</h2>";

for (const [model, crop] of Object.entries(result.predictions)) {
    output += `<p><b>${model}:</b> ${crop}</p>`;
}

// Final Recommendation
output += `
    <hr>
    <h2>🌱 Final Crop Recommendation</h2>
    <h1>${result.final_recommendation.toUpperCase()}</h1>
    <h3>Model Agreement: ${result.votes}/4</h3>
`;

document.getElementById("result").innerHTML = output;
        } catch (error) {

            document.getElementById("result").innerText =
                "Error: " + error.message;

        } finally {

            button.innerText = "Recommend Crop";
            button.disabled = false;

        }

    });

});