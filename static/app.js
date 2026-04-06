let charts = {}
let currentPeriod = 'day'
let updateInterval;

const PALETTE = ['#4682B4', '#FF6B6B', '#4ECDC4', '#F7DC6F', '#96CEB4', '#DDA0DD', '#1E90FF'];

function setPeriod(period) {
    currentPeriod = period;
    document.querySelectorAll('.period-btn').forEach(btn => {
        btn.classList.remove('active');
        if (btn.dataset.period === period) btn.classList.add('active');
    });
    Object.keys(charts).forEach(id => { if (charts[id]) charts[id].resetZoom(); });
    clearInterval(updateInterval);
    let delay = period === 'day' ? 5000 : 60000;
    updateInterval = setInterval(load, delay);
    load();
}

function load() {
    fetch("/api/devices")
        .then(r => r.json())
        .then(devices => {
            devices.forEach(dev => ensureCard(dev));
            devices.forEach(dev => update(dev.id));
        });
}

window.resetZoom = function(id) { if (charts[id]) charts[id].resetZoom(); }

function ensureCard(dev) {
    const cardId = "card-" + dev.id;
    if (document.getElementById(cardId)) {
        document.querySelector(`#${cardId} h3`).textContent = `${dev.name} (ID ${dev.id})`;
        return;
    }

    const div = document.createElement("div");
    div.className = "card dashboard-card";
    div.id = cardId;

    div.innerHTML = `
        <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px;">
            <h3 style="margin: 0;">${dev.name} (ID ${dev.id})</h3>
            <button onclick="resetZoom(${dev.id})" style="padding: 4px 10px; cursor: pointer; background: #e2e8f0; border: 1px solid #cbd5e1; border-radius: 4px; font-size: 12px;">🔍 Сбросить масштаб</button>
        </div>
        <div id="chart-wrap-${dev.id}" class="chart-wrap" style="height: 250px;">
            <canvas id="c${dev.id}"></canvas>
        </div>
        <div id="meta-${dev.id}" class="chart-meta"></div>
    `;
    document.getElementById("devices").appendChild(div);

    charts[dev.id] = new Chart(document.getElementById("c" + dev.id), {
        type: "line",
        data: { labels: [], datasets: [] },
        options: {
            responsive: true, maintainAspectRatio: false, animation: false,
            interaction: { mode: "index", intersect: false },
            scales: { y: { beginAtZero: true }, x: { ticks: { maxTicksLimit: 20 } } },
            plugins: {
                legend: { labels: { usePointStyle: true, boxWidth: 8 } },
                tooltip: { callbacks: { label: (ctx) => `${ctx.dataset.label}: ${Math.round(ctx.parsed.y * 100)/100}${ctx.dataset.unit ? ' '+ctx.dataset.unit : ''}` } },
                zoom: { pan: { enabled: true, mode: 'x' }, zoom: { wheel: { enabled: true }, pinch: { enabled: true }, mode: 'x' } }
            }
        }
    });
}

function update(id) {
    const periodMap = { 'day': 86400, 'week': 604800, 'month': 2592000 };
    const seconds = periodMap[currentPeriod] || 86400;

    Promise.all([
        fetch(`/api/data/${id}/${seconds}`).then(r => r.json()),
        fetch(`/api/data/${id}/86400`).then(r => r.json()),
        fetch(`/api/channels/${id}`).then(r => r.json()).catch(() => [])
    ]).then(([rows, dayRows, channels]) => {
        if (!charts[id]) return;

        const channelInfo = {};

        // Сортируем каналы по времени создания (по их ID в базе)
        channels.sort((a, b) => a.id - b.id);

        // ЖЕСТКАЯ ПРИВЯЗКА: Первый канал в настройках = первое значение с платы (ID 1)
        channels.forEach((ch, index) => {
            const dataIndexId = String(index + 1);
            channelInfo[dataIndexId] = {
                label: ch.name || `Канал ${index + 1}`,
                unit: ch.measure || ch.unit || "",
                color: ch.color || PALETTE[index % PALETTE.length],
                target: Number(ch.target_value || 0),
                multiplier: Number(ch.multiplier || 1),
                yMax: Number(ch.height || 0)
            };
        });

        const timeMap = new Map();

        rows.forEach(x => {
            // Данные от Orange Pi нумеруются с 1
            let chId = x.channel_id != null ? String(x.channel_id) : "1";

            // СТРОГОЕ ПРАВИЛО: Если канала нет в настройках пользователя - полностью игнорируем эти данные!
            if (!channelInfo[chId]) return;

            let rawVal = (x.value !== undefined && x.value !== null) ? Number(x.value) : 0;
            let finalVal = rawVal * channelInfo[chId].multiplier;

            if (!timeMap.has(x.time)) timeMap.set(x.time, {});
            timeMap.get(x.time)[chId] = finalVal;
        });

        const sortedTimes = Array.from(timeMap.keys()).sort((a, b) => a - b);
        const labels = sortedTimes.map(ts => {
            let date = new Date(ts * 1000);
            return currentPeriod === 'day'
                ? date.toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})
                : date.toLocaleString([], {day: '2-digit', month: '2-digit', hour: '2-digit', minute:'2-digit'});
        });

        const datasets = Object.entries(channelInfo).map(([chId, info]) => {
            let bgColor = info.color.startsWith('#') ? info.color + '60' : info.color;
            return {
                label: info.label, unit: info.unit,
                data: sortedTimes.map(t => timeMap.get(t)[chId] !== undefined ? timeMap.get(t)[chId] : null),
                borderColor: info.color, backgroundColor: bgColor, borderWidth: 1, fill: true, tension: 0, spanGaps: false, pointRadius: 0
            };
        });

        let globalYMax = 0;
        Object.values(channelInfo).forEach(info => { if (info.yMax > globalYMax) globalYMax = info.yMax; });
        if (globalYMax > 0) charts[id].options.scales.y.max = globalYMax;
        else delete charts[id].options.scales.y.max;

        charts[id].data.labels = labels;
        charts[id].data.datasets = datasets;
        charts[id].update('none');

        const dayStats = {};
        dayRows.forEach(x => {
            let chId = x.channel_id != null ? String(x.channel_id) : "1";
            let rawVal = (x.value !== undefined && x.value !== null) ? Number(x.value) : 0;
            // СТРОГОЕ ПРАВИЛО ДЛЯ СТАТИСТИКИ: Считаем только те каналы, что есть в настройках
            if (channelInfo[chId]) {
                dayStats[chId] = (dayStats[chId] || 0) + (rawVal * channelInfo[chId].multiplier);
            }
        });

        const metaEl = document.getElementById(`meta-${id}`);
        if (metaEl) {
            if (Object.keys(channelInfo).length === 0) {
                metaEl.innerHTML = "<span style='color:#dc3545; font-weight:bold;'>⚠️ Настройте каналы для отображения данных</span>";
            } else {
                const metaLines = Object.entries(channelInfo).map(([chId, info]) => {
                    let sum = Math.round((dayStats[chId] || 0) * 100) / 100;
                    return `<span style="color:${info.color}">●</span> ${info.label}: ${sum}${info.target > 0 ? '/'+info.target : ''}`;
                });
                metaEl.innerHTML = metaLines.join(" | ");
            }
        }
    }).catch(err => console.error("Ошибка обновления:", err));
}

updateInterval = setInterval(load, 5000);
load();