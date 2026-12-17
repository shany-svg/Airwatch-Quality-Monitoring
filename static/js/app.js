const refreshElement = document.getElementById("refreshInterval");
if ("scrollRestoration" in window.history) {
  window.history.scrollRestoration = "manual";
}

if (refreshElement) {
  const seconds = Math.max(5, Number(refreshElement.content) || 5);
  const liveUrl = "/live/dashboard/";

  const setText = (id, value, suffix = "") => {
    const element = document.getElementById(id);
    if (element) element.innerHTML = `${value}${suffix ? `<small>${suffix}</small>` : ""}`;
  };

  const formatNumber = (value, digits = 1) => {
    return value === null || value === undefined ? "--" : Number(value).toFixed(digits);
  };

  const updateDashboard = async () => {
    const scrollPosition = window.scrollY;
    try {
      const response = await fetch(liveUrl, {
        headers: { "X-Requested-With": "XMLHttpRequest" },
        cache: "no-store",
      });
      if (!response.ok) return;
      const data = await response.json();

      setText("liveTotalNodes", data.total_nodes);
      setText("liveOnlineNodes", data.online_nodes);
      setText("liveWarningNodes", data.warning_nodes);
      setText("liveOfflineNodes", data.offline_nodes);
      setText("liveActiveAlarms", data.active_alarms);
      setText("liveTemperature", formatNumber(data.totals.temperature, 1), "C");
      setText("liveHumidity", formatNumber(data.totals.humidity, 1), "%");
      setText("liveAqi", formatNumber(data.totals.aqi, 1));
      setText("liveEco2", formatNumber(data.totals.eco2, 0), "ppm");
      setText("liveTvoc", formatNumber(data.totals.tvoc, 0), "ppb");

      const healthGauge = document.getElementById("liveHealthGauge");
      const healthScore = document.getElementById("liveHealthScore");
      const healthLabel = document.getElementById("liveHealthLabel");
      if (healthGauge) {
        healthGauge.dataset.score = data.health_score;
        healthGauge.style.setProperty("--score", data.health_score);
      }
      if (healthScore) healthScore.textContent = data.health_score;
      if (healthLabel) {
        healthLabel.textContent = data.health_label;
        healthLabel.style.color = data.health_score >= 80 ? "#198754" : data.health_score >= 60 ? "#b7791f" : "#b42318";
      }

      data.nodes.forEach((node) => {
        const communication = document.querySelector(`[data-communication-node="${node.node_id}"]`);
        if (!communication) return;
        const dot = communication.querySelector(".communication-node-dot");
        const time = communication.querySelector(".communication-time");
        if (dot) {
          dot.className = `communication-node-dot ${node.status.toLowerCase()}`;
        }
        if (time) {
          time.textContent = node.last_seen ? "Signal received" : "No signal";
        }
      });

      const alertFeed = document.getElementById("liveAlertFeed");
      if (alertFeed) {
        if (!data.alarms || data.alarms.length === 0) {
          alertFeed.innerHTML = `<div class="alert-feed-empty"><i class="bi bi-shield-check"></i><span>No active incidents</span></div>`;
        } else {
          alertFeed.innerHTML = data.alarms.slice(0, 5).map((alarm) => `
            <div class="alert-feed-item ${alarm.severity === "DANGEROUS" ? "danger" : alarm.severity === "WARNING" ? "warning" : ""}">
              <span class="alert-feed-icon"><i class="bi bi-exclamation-triangle"></i></span>
              <div><strong>${alarm.alarm_type}</strong><small>${alarm.node_id} &middot; ${alarm.created_at}</small></div>
            </div>`).join("");
        }
      }

      data.nodes.forEach((node) => {
        const card = document.querySelector(`[data-node-id="${node.node_id}"]`);
        if (!card) return;

        card.dataset.status = node.status;
        card.classList.remove("status-online", "status-warning", "status-offline");
        card.classList.add(`status-${node.status.toLowerCase()}`);

        const statusPill = card.querySelector("[data-status-pill]");
        if (statusPill) {
          statusPill.className = `node-status-pill ${node.status === "Online" ? "is-online" : node.status === "Warning" ? "is-warning" : "is-offline"}`;
          const statusText = statusPill.querySelector("[data-status-text]");
          if (statusText) statusText.textContent = node.status;
        }

        const alarmSummary = card.querySelector("[data-alarm-summary]");
        if (alarmSummary) {
          alarmSummary.className = node.active_alarm_count ? "sensor-alarm-count" : "sensor-alarm-clear";
          alarmSummary.innerHTML = node.active_alarm_count
            ? `<i class="bi bi-bell-fill"></i>${node.active_alarm_count} active`
            : `<i class="bi bi-shield-check"></i>No active alarms`;
        }

        if (node.reading) {
          card.dataset.airStatus = node.reading.air_quality_status;
          const quality = card.querySelector("[data-air-quality]");
          if (quality) {
            quality.className = `quality-${node.reading.air_quality_status.toLowerCase()}`;
            const qualityText = quality.querySelector("[data-air-quality-text]");
            if (qualityText) qualityText.textContent = node.reading.air_quality_status;
          }

          const readingValues = {
            temperature: `${node.reading.temperature}<small>C</small>`,
            humidity: `${node.reading.humidity}<small>%</small>`,
            aqi: `${node.reading.aqi}`,
            eco2: `${node.reading.eco2}<small>ppm</small>`,
            tvoc: `${node.reading.tvoc}<small>ppb</small>`,
          };
          Object.entries(readingValues).forEach(([key, value]) => {
            const element = card.querySelector(`[data-reading="${key}"]`);
            if (element) element.innerHTML = value;
          });
        }
      });

      if (typeof window.updateDashboardChart === "function") {
        window.updateDashboardChart(data.chart);
      }
      window.requestAnimationFrame(() => window.scrollTo(0, scrollPosition));
    } catch (error) {
      console.warn("Dashboard live update failed.", error);
    }
  };

  let refreshing = false;
  window.setInterval(() => {
    if (!refreshing) {
      refreshing = true;
      updateDashboard().finally(() => { refreshing = false; });
    }
  }, seconds * 1000);
}

