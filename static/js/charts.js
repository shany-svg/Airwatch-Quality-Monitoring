const dataElement = document.getElementById("chartData");
if (dataElement && window.Chart) {
  const data = JSON.parse(dataElement.textContent);
  function draw(id, label, values, color) {
    const canvas = document.getElementById(id);
    if (!canvas) return;
    new Chart(canvas, { type:"line", data:{ labels:data.labels, datasets:[{label, data:values, borderColor:color, backgroundColor:color+"33", fill:true, tension:.25}] }, options:{responsive:true, maintainAspectRatio:false} });
  }
  draw("temperatureChart","Temperature (C)",data.temperature,"#d97706");
  draw("humidityChart","Humidity (%)",data.humidity,"#2563eb");
  draw("aqiChart","AQI",data.aqi,"#7c3aed");
  draw("eco2Chart","eCO2 (ppm)",data.eco2,"#dc3545");
  draw("tvocChart","TVOC (ppb)",data.tvoc,"#198754");
}
