const dashboardDataElement = document.getElementById("dashboardChartData");
const dashboardCanvas = document.getElementById("dashboardTrendChart");

if (dashboardDataElement && dashboardCanvas && window.Chart) {
  const dashboardData = JSON.parse(dashboardDataElement.textContent);
  const dashboardTrendChart = new Chart(dashboardCanvas, {
    type: "line",
    data: {
      labels: dashboardData.labels,
      datasets: [
        {
          label: "Temperature C",
          data: dashboardData.temperature,
          borderColor: "#b7791f",
          backgroundColor: "rgba(183,121,31,.08)",
          borderWidth: 2,
          pointRadius: 2,
          tension: .35,
          fill: true,
        },
        {
          label: "Humidity %",
          data: dashboardData.humidity,
          borderColor: "#2563eb",
          backgroundColor: "rgba(37,99,235,.05)",
          borderWidth: 2,
          pointRadius: 2,
          tension: .35,
          fill: true,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { intersect: false, mode: "index" },
      plugins: {
        legend: { position: "bottom", labels: { boxWidth: 10, boxHeight: 10, font: { size: 10 } } },
      },
      scales: {
        x: { grid: { display: false }, ticks: { font: { size: 9 }, maxTicksLimit: 6 } },
        y: { beginAtZero: false, grid: { color: "#e9edf3" }, ticks: { font: { size: 9 } } },
      },
    },
  });

  window.updateDashboardChart = (chartData) => {
    if (!chartData) return;
    dashboardTrendChart.data.labels = chartData.labels || [];
    dashboardTrendChart.data.datasets[0].data = chartData.temperature || [];
    dashboardTrendChart.data.datasets[1].data = chartData.humidity || [];
    dashboardTrendChart.update("none");
  };
}
