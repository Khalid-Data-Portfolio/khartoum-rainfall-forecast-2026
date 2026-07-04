const { weekly, monthly } = window.KHARTOUM_WEATHER_DATA;

const MONTHS_AR = {
  June: "يونيو",
  July: "يوليو",
  August: "أغسطس",
  September: "سبتمبر",
  October: "أكتوبر",
  November: "نوفمبر",
  December: "ديسمبر",
};

function fmt(value, digits = 1) {
  return Number(value || 0).toLocaleString("ar-EG", {
    maximumFractionDigits: digits,
    minimumFractionDigits: digits,
  });
}

function dateRange(row) {
  const start = new Date(row.week_start);
  const end = new Date(row.week_end);
  const options = { month: "short", day: "numeric" };
  return `${start.toLocaleDateString("ar-EG", options)} - ${end.toLocaleDateString("ar-EG", options)}`;
}

function translateSummary(summary) {
  return summary
    .replace("very hot", "حار جدًا")
    .replace("hot", "حار")
    .replace("warm", "دافئ")
    .replace("partly rainy", "أمطار محتملة")
    .replace("mostly dry", "جاف غالبًا")
    .replace("rainy", "ممطر")
    .replace("moderate wind", "رياح متوسطة")
    .replace("light wind", "رياح خفيفة")
    .replace("windy", "رياح نشطة");
}

function rainClass(row) {
  if (row.predicted_rain_total_mm >= 5) return "rainy";
  if (row.predicted_rain_total_mm < 1) return "dry";
  return "";
}

function setKpis() {
  const totalRain = weekly.reduce((sum, row) => sum + row.predicted_rain_total_mm, 0);
  const peakWeek = weekly.reduce((best, row) =>
    row.predicted_rain_total_mm > best.predicted_rain_total_mm ? row : best
  );
  const peakMonth = monthly.reduce((best, row) =>
    row.predicted_rain_total_mm > best.predicted_rain_total_mm ? row : best
  );
  const avgTemp = weekly.reduce((sum, row) => sum + row.predicted_temp_mean_c, 0) / weekly.length;

  document.getElementById("totalRain").textContent = `${fmt(totalRain)} ملم`;
  document.getElementById("peakMonth").textContent = MONTHS_AR[peakMonth.month_name] || peakMonth.month_name;
  document.getElementById("peakMonthRain").textContent = `${fmt(peakMonth.predicted_rain_total_mm)} ملم`;
  document.getElementById("peakWeek").textContent = `الأسبوع ${peakWeek.week_index}`;
  document.getElementById("peakWeekRain").textContent = `${dateRange(peakWeek)} - ${fmt(peakWeek.predicted_rain_total_mm)} ملم`;
  document.getElementById("avgTemp").textContent = `${fmt(avgTemp)}°C`;
}

function drawWeeklyChart() {
  const canvas = document.getElementById("weeklyChart");
  const ctx = canvas.getContext("2d");
  const width = canvas.width;
  const height = canvas.height;
  const pad = { top: 28, right: 46, bottom: 58, left: 56 };
  const chartW = width - pad.left - pad.right;
  const chartH = height - pad.top - pad.bottom;
  const maxRain = Math.max(...weekly.map((row) => row.upper_rain_total_mm), 10);
  const minTemp = Math.min(...weekly.map((row) => row.predicted_temp_mean_c)) - 1;
  const maxTemp = Math.max(...weekly.map((row) => row.predicted_temp_mean_c)) + 1;
  const barGap = 4;
  const barW = chartW / weekly.length - barGap;

  ctx.clearRect(0, 0, width, height);
  ctx.font = "20px Segoe UI";
  ctx.fillStyle = "#17201b";
  ctx.fillText("المطر الأسبوعي والحرارة المتوسطة", pad.left, 24);

  ctx.strokeStyle = "#d9ded6";
  ctx.lineWidth = 1;
  for (let i = 0; i <= 4; i += 1) {
    const y = pad.top + (chartH / 4) * i;
    ctx.beginPath();
    ctx.moveTo(pad.left, y);
    ctx.lineTo(width - pad.right, y);
    ctx.stroke();
  }

  weekly.forEach((row, index) => {
    const x = pad.left + index * (barW + barGap);
    const barH = (row.predicted_rain_total_mm / maxRain) * chartH;
    const y = pad.top + chartH - barH;
    ctx.fillStyle = row.predicted_rain_total_mm >= 5 ? "#0e4f86" : "#2077b4";
    ctx.fillRect(x, y, barW, barH);

    if (index % 2 === 0) {
      ctx.save();
      ctx.fillStyle = "#667067";
      ctx.font = "12px Segoe UI";
      ctx.translate(x + barW / 2, height - 28);
      ctx.rotate(-Math.PI / 5);
      ctx.textAlign = "center";
      ctx.fillText(String(row.week_index), 0, 0);
      ctx.restore();
    }
  });

  ctx.beginPath();
  weekly.forEach((row, index) => {
    const x = pad.left + index * (barW + barGap) + barW / 2;
    const y = pad.top + chartH - ((row.predicted_temp_mean_c - minTemp) / (maxTemp - minTemp)) * chartH;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.strokeStyle = "#c84c31";
  ctx.lineWidth = 3;
  ctx.stroke();

  ctx.fillStyle = "#667067";
  ctx.font = "13px Segoe UI";
  ctx.fillText("الأسبوع", width / 2 - 20, height - 8);
  ctx.fillText("ملم", 12, pad.top + 8);
  ctx.fillStyle = "#c84c31";
  ctx.fillText("°C", width - 28, pad.top + 8);
}

function renderMonthlyBars() {
  const holder = document.getElementById("monthlyBars");
  const maxRain = Math.max(...monthly.map((row) => row.predicted_rain_total_mm), 1);
  holder.innerHTML = monthly
    .map((row) => {
      const width = (row.predicted_rain_total_mm / maxRain) * 100;
      return `
        <div class="month-row">
          <strong>${MONTHS_AR[row.month_name] || row.month_name}</strong>
          <div class="bar-track"><div class="bar-fill" style="width:${width}%"></div></div>
          <span>${fmt(row.predicted_rain_total_mm)} ملم</span>
        </div>
      `;
    })
    .join("");
}

function populateFilters() {
  const monthFilter = document.getElementById("monthFilter");
  monthly.forEach((row) => {
    const option = document.createElement("option");
    option.value = String(row.month);
    option.textContent = MONTHS_AR[row.month_name] || row.month_name;
    monthFilter.appendChild(option);
  });
}

function filteredWeekly() {
  const month = document.getElementById("monthFilter").value;
  const rain = document.getElementById("rainFilter").value;
  return weekly.filter((row) => {
    const rowMonth = new Date(row.week_start).getMonth() + 1;
    const monthOk = month === "all" || Number(month) === rowMonth;
    const rainOk =
      rain === "all" ||
      (rain === "dry" && row.predicted_rain_total_mm < 1) ||
      (rain === "moderate" && row.predicted_rain_total_mm >= 1 && row.predicted_rain_total_mm < 5) ||
      (rain === "high" && row.predicted_rain_total_mm >= 5);
    return monthOk && rainOk;
  });
}

function renderTable() {
  const tbody = document.getElementById("weeklyTable");
  tbody.innerHTML = filteredWeekly()
    .map(
      (row) => `
      <tr>
        <td>الأسبوع ${row.week_index}</td>
        <td>${dateRange(row)}</td>
        <td><span class="badge ${rainClass(row)}">${translateSummary(row.weather_summary)}</span></td>
        <td>${fmt(row.predicted_rain_total_mm)} ملم</td>
        <td>${fmt(row.predicted_rain_probability_pct, 0)}%</td>
        <td>${fmt(row.predicted_temp_mean_c)}°C</td>
        <td>${fmt(row.predicted_temp_max_mean_c)}°C</td>
        <td>${fmt(row.predicted_wind_speed_max_kmh)} كم/س</td>
      </tr>
    `
    )
    .join("");
}

function renderInsights() {
  const peakWeek = weekly.reduce((best, row) =>
    row.predicted_rain_total_mm > best.predicted_rain_total_mm ? row : best
  );
  const rainyWeeks = weekly.filter((row) => row.predicted_rain_total_mm >= 5).length;
  const dryWeeks = weekly.filter((row) => row.predicted_rain_total_mm < 1).length;
  const august = monthly.find((row) => row.month_name === "August");

  document.getElementById("insights").innerHTML = `
    <li>ذروة الموسم المتوقعة في أغسطس، بإجمالي يقارب ${fmt(august.predicted_rain_total_mm)} ملم.</li>
    <li>أقوى أسبوع متوقع هو الأسبوع ${peakWeek.week_index} (${dateRange(peakWeek)}) بكمية ${fmt(peakWeek.predicted_rain_total_mm)} ملم.</li>
    <li>عدد الأسابيع ذات المطر الواضح نسبيًا: ${rainyWeeks} أسابيع، مقابل ${dryWeeks} أسابيع جافة تقريبًا.</li>
    <li>يونيو ونوفمبر وديسمبر تبدو جافة غالبًا، بينما النشاط الحقيقي يتركز بين يوليو وسبتمبر.</li>
  `;
}

function init() {
  setKpis();
  drawWeeklyChart();
  renderMonthlyBars();
  populateFilters();
  renderTable();
  renderInsights();
  document.getElementById("monthFilter").addEventListener("change", renderTable);
  document.getElementById("rainFilter").addEventListener("change", renderTable);
}

init();
