let activeIndicators = [];

function sendMessage() {
    const input = document.getElementById("chatInput");
    const msg = input.value.trim();
    if (!msg) return;

    const messages = document.getElementById("messages");
    const userMsg = document.createElement("p");
    userMsg.innerHTML = "<strong>You:</strong> " + msg;
    messages.appendChild(userMsg);

    fetch("/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: msg })
    })
    .then(res => res.json())
    .then(data => {
        const botMsg = document.createElement("p");
        botMsg.innerHTML = "<strong>Bot:</strong> " + data.reply;
        messages.appendChild(botMsg);
        messages.scrollTop = messages.scrollHeight;

        if (data.indicators && data.indicators.length > 0) {
            activeIndicators = [...new Set([...activeIndicators, ...data.indicators])];
            loadChart();
        }
    });

    input.value = "";
}

function loadChart() {
    const ticker = document.getElementById("ticker").value;
    const period = document.getElementById("period").value;
    const interval = document.getElementById("interval").value;

    document.getElementById("chart-box").innerHTML = "<p>Loading chart...</p>";

    fetch("/get_chart", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ticker, period, interval, indicators: activeIndicators })
    })
    .then(res => res.json())
    .then(data => {
        if (data.chart) {
            const iframe = document.createElement("iframe");
            iframe.style.width = "100%";
            iframe.style.height = "650px";
            iframe.style.border = "none";
            iframe.srcdoc = data.chart;   // ✅ renders the plotly chart
            document.getElementById("chart-box").innerHTML = "";
            document.getElementById("chart-box").appendChild(iframe);
        } else {
            document.getElementById("chart-box").innerHTML = "<p>Error: " + data.error + "</p>";
        }
    });
}
