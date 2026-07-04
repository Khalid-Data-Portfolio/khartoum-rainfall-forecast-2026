const { accuracyWeekly = [], accuracyMetrics = [] } = window.KHARTOUM_WEATHER_DATA;
const metrics = accuracyMetrics[0] || {};

function fmt(value, digits = 1) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "--";
  return Number(value).toLocaleString("ar-EG", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

function shortDate(value) {
  return new Date(value).toLocaleDateString("ar-EG", { month: "short", day: "numeric" });
}

function range(row) {
  return `${shortDate(row.week_start)} - ${shortDate(row.week_end)}`;
}

function setKpis() {
  if (!accuracyWeekly.length) {
    document.getElementById("noActualData").hidden = false;
    return;
  }

  document.getElementById("actualLastDate").textContent = metrics.actual_last_date || "--";
  document.getElementById("overallAccuracy").textContent = `${fmt(metrics.overall_accuracy_pct, 0)}%`;
  document.getElementById("rainMae").textContent = `${fmt(metrics.rain_mae_mm)} ملم`;
  document.getElementById("tempMae").textContent = `${fmt(metrics.temp_mae_c)}°C`;
  document.getElementById("rainEventAccuracy").textContent = `${fmt(metrics.rain_event_accuracy_pct, 0)}%`;
}

function drawAccuracyChart() {
  if (!accuracyWeekly.length) return;
  const canvas = document.getElementById("accuracyChart");
  const ctx = canvas.getContext("2d");
  const width = canvas.width;
  const height = canvas.height;
  const pad = { top: 30, right: 42, bottom: 58, left: 54 };
  const chartW = width - pad.left - pad.right;
  const chartH = height - pad.top - pad.bottom;
  const maxRain = Math.max(
    ...accuracyWeekly.map((row) => row.predicted_rain_total_mm),
    ...accuracyWeekly.map((row) => row.actual_rain_total_mm),
    2
  );
  const groupW = chartW / accuracyWeekly.length;
  const barW = Math.max(14, groupW * 0.28);

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#17201b";
  ctx.font = "20px Segoe UI";
  ctx.fillText("مقارنة المطر الأسبوعي: المتوقع مقابل الفعلي", pad.left, 24);

  ctx.strokeStyle = "#d9ded6";
  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
  }

  accuracyWeekly.forEach((row, index) => {
    const center = pad.left + index * groupW + groupW / 2;
    const predictedH = (row.predicted_rain_total_mm / maxRain) * chartH;
    const actualH = (row.actual_rain_total_mm / maxRain) * chartH;
    ctx.fillStyle = "#2077b4";
    ctx.fillRect(center - barW - 2, pad.top + chartH - predictedH, barW, predictedH);
    ctx.fillStyle = "#387a55";
    ctx.fillRect(center + 2, pad.top + chartH - actualH, barW, actualH);
    ctx.fillStyle = "#667067";
    ctx.font = "12px Segoe UI";
    ctx.textAlign = "center";
    ctx.fillText(String(row.week_index), center, height - 28);
  });

  ctx.textAlign = "right";
  ctx.font = "14px Segoe UI";
  ctx.fillStyle = "#2077b4";
  ctx.fillText("توقع", width - 120, 28);
  ctx.fillStyle = "#387a55";
  ctx.fillText("فعلي", width - 60, 28);
}

function renderTable() {
  const tbody = document.getElementById("accuracyTable");
  tbody.innerHTML = accuracyWeekly
    .map((row) => {
      const complete = row.week_complete === true || row.week_complete === "True";
      return `
        <tr>
          <td>الأسبوع ${row.week_index}</td>
          <td>${range(row)}</td>
          <td>${row.actual_days_available}/${row.days_in_week} ${complete ? "" : "<span class='badge dry'>غير مكتمل</span>"}</td>
          <td>${fmt(row.predicted_rain_total_mm)} ملم</td>
          <td>${fmt(row.actual_rain_total_mm)} ملم</td>
          <td>${fmt(row.rain_abs_error_mm)} ملم</td>
          <td>${fmt(row.predicted_temp_mean_c)}°C</td>
          <td>${fmt(row.actual_temp_mean_c)}°C</td>
          <td><span class="badge ${row.overall_accuracy_pct >= 70 ? "rainy" : ""}">${fmt(row.overall_accuracy_pct, 0)}%</span></td>
        </tr>
      `;
    })
    .join("");
}

function init() {
  setKpis();
  drawAccuracyChart();
  renderTable();
}

init();
