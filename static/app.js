let charts = {};
let currentPeriod = 'day';
let updateInterval;

window.resetZoom = function(id) {
    if (charts[id]) charts[id].resetZoom();
}
function ensureCard(dev) {
    const cardId = "card-" + dev.id;
    if (document.getElementById(cardId)) {
        const titleEl = document.querySelector(`#${cardId} h3`);
        if (titleEl) titleEl.textContent = `${dev.name || 'Устройство'} (ID ${dev.id})`;
        return;
    }

    const div = document.createElement("div");
    div.className = "card dashboard-card";
    div.id = cardId;

    div.innerHTML = `
        <div class="card-header" style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; flex-wrap: wrap; gap: 10px;">
            <h3 style="margin: 0; font-size: 16px;">${dev.name || 'Устройство'} (ID ${dev.id})</h3>
            <div id="sys-info-${dev.id}" class="sys-info" style="display: flex; gap: 8px; font-size: 11px; background: #f1f5f9; padding: 4px 8px; border-radius: 6px; color: #475569;"></div>
            <button onclick="resetZoom(${dev.id})" style="padding: 4px 8px; cursor: pointer; background: #fff; border: 1px solid #cbd5e1; border-radius: 4px; font-size: 11px;">
                🔍 Сбросить масштаб
            </button>
        </div>
        <div id="chart-wrap-${dev.id}" class="chart-wrap" style="height: 250px; position: relative;">
            <canvas id="c${dev.id}"></canvas>
        </div>
        <div id="meta-${dev.id}" class="chart-meta" style="margin-top: 12px; font-size: 12px; border-top: 1px solid #f1f5f9; padding-top: 8px;">
            Загрузка данных...
        </div>
    `;
    document.getElementById("devices").appendChild(div);

    const ctx = document.getElementById("c" + dev.id).getContext('2d');

    // КОНФИГУРАЦИЯ ГРАФИКА КАК НА ФОТО
    charts[dev.id] = new Chart(ctx, {
        type: "line",
        data: { datasets: [] },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                y: {
                    beginAtZero: true,
                    min: 0,
                    grid: { color: '#e5e7eb' },
                    ticks: { font: { size: 10 } }
                },
                x: {
                    type: 'time',
                    time: {
                        unit: 'hour',
                        displayFormats: { hour: 'HH:mm', day: 'dd.MM' }
                    },
                    grid: { display: false },
                    ticks: { font: { size: 10 }, maxRotation: 0 }
                }
            },
            plugins: {
                legend: { display: false }, // Убираем легенду для чистоты (как на фото)
                tooltip: {
                    backgroundColor: 'rgba(0, 0, 0, 0.8)',
                    callbacks: {
                        title: (ctx) => new Date(ctx[0].parsed.x).toLocaleString(),
                        label: (ctx) => ` Значение: ${Math.round(ctx.parsed.y * 100)/100}`
                    }
                },
                zoom: {
                    pan: { enabled: true, mode: 'x' },
                    zoom: {
                        wheel: { enabled: true },
                        drag: {
                            enabled: true,
                            backgroundColor: 'rgba(54, 162, 235, 0.3)'
                        },
                        mode: 'x'
                    }
                }
            }
        }
    });
}
function load() {
    fetch("/api/devices")
        .then(r => r.json())
        .then(devices => {
            devices.forEach(dev => {
                ensureCard(dev);
                update(dev.id);
            });
        })
        .catch(err => console.error("Ошибка загрузки устройств:", err));
}
function update(id) {
    const periodMap = { 'day': 86400, 'week': 604800, 'month': 2592000 };
    const seconds = periodMap[currentPeriod] || 86400;

    Promise.all([
        fetch(`/api/data/${id}/${seconds}`).then(r => r.json()),
        fetch(`/api/data/${id}/86400`).then(r => r.json()),
        fetch(`/api/channels/${id}`).then(r => r.json()),
        fetch(`/api/device/${id}/sysinfo`).then(r => r.json())
    ]).then(([rows, dayRows, channels, sysinfo]) => {
        if (!charts[id]) return;

        // Системная инфо
        const sysEl = document.getElementById(`sys-info-${id}`);
        if (sysinfo && sysEl) {
            const uptimeH = Math.floor(sysinfo.uptime / 3600) || 0;
            const temp = sysinfo.cpu_temp ? `${Math.round(sysinfo.cpu_temp)}°C` : '—';
            const ram = sysinfo.v_ram ? `${Math.round(sysinfo.v_ram)}%` : '—';
            const tempColor = sysinfo.cpu_temp > 65 ? '#ef4444' : (sysinfo.cpu_temp > 50 ? '#f59e0b' : '#10b981');
            sysEl.innerHTML = `<span title="Аптайм">🕒 ${uptimeH}ч</span> <span style="color: ${tempColor}; font-weight: bold;">🌡️ ${temp}</span> <span>📊 RAM: ${ram}</span>`;
        }

        // Подготовка каналов
        const channelInfo = {};
        channels.forEach((ch, index) => {
            channelInfo[String(index + 1)] = {
                label: ch.name || `Канал ${index + 1}`,
                unit: ch.measure || ch.unit || "",
                target: Number(ch.target_value || 0),
                multiplier: Number(ch.multiplier || 1),
                yMax: Number(ch.height || 0)
            };
        });

        // Сборка данных для точек графика
        const timeMap = new Map();
        rows.forEach(x => {
            let chId = x.channel_id != null ? String(x.channel_id) : "1";
            if (!channelInfo[chId]) return;
            let finalVal = (Number(x.value) || 0) * channelInfo[chId].multiplier;
            if (!timeMap.has(x.time)) timeMap.set(x.time, {});
            timeMap.get(x.time)[chId] = finalVal;
        });

        const sortedTimes = Array.from(timeMap.keys()).sort((a, b) => a - b);

        // ФИКСИРУЕМ ШКАЛУ ВРЕМЕНИ НА 24 ЧАСА (или неделю/месяц)
        const nowMs = Date.now();
        charts[id].options.scales.x.min = nowMs - (seconds * 1000);
        charts[id].options.scales.x.max = nowMs;
        charts[id].options.scales.x.time.unit = currentPeriod === 'day' ? 'hour' : 'day';

        // НАСТРОЙКА ДИЗАЙНА КАК НА ФОТО (Ступеньки, заливка серым)
        const datasets = Object.entries(channelInfo).map(([chId, info]) => {
            return {
                label: info.label,
                data: sortedTimes.map(t => ({
                    x: t * 1000,
                    y: timeMap.get(t)[chId] !== undefined ? timeMap.get(t)[chId] : 0
                })),
                borderColor: '#333333', // Темно-серые границы
                backgroundColor: 'rgba(128, 128, 128, 0.8)', // Серая заливка
                borderWidth: 1,
                fill: 'origin', // Заливать до низа
                stepped: 'middle', // Делает "квадратные" графики как на фото
                pointRadius: 0 // Убираем кружочки на точках
            };
        });

        let globalYMax = 0;
        Object.values(channelInfo).forEach(info => { if (info.yMax > globalYMax) globalYMax = info.yMax; });
        if (globalYMax > 0) charts[id].options.scales.y.max = globalYMax;

        charts[id].data.datasets = datasets;
        charts[id].update('none');

        // Статистика внизу
        const dayStats = {};
        dayRows.forEach(x => {
            let chId = x.channel_id != null ? String(x.channel_id) : "1";
            if (channelInfo[chId]) dayStats[chId] = (dayStats[chId] || 0) + ((Number(x.value) || 0) * channelInfo[chId].multiplier);
        });

        const metaEl = document.getElementById(`meta-${id}`);
        if (metaEl && Object.keys(channelInfo).length > 0) {
            metaEl.style.display = "flex";
            metaEl.style.flexWrap = "wrap";
            metaEl.innerHTML = Object.entries(channelInfo).map(([chId, info]) => {
                let sum = Math.round((dayStats[chId] || 0) * 100) / 100;
                let percent = info.target > 0 ? Math.min(Math.round((sum / info.target) * 100), 100) : 0;
                let bar = info.target > 0 ? `<div style="width:100%; background:#e2e8f0; height:6px; margin-top:4px;"><div style="width:${percent}%; background:#1f2d3d; height:100%;"></div></div>` : '';
                return `<div style="margin-bottom: 12px; flex: 1; min-width: 140px; padding-right: 15px;">
                            <div style="display:flex; justify-content:space-between;"><span>${info.label}</span> <b>${sum} ${info.unit}</b></div>${bar}
                        </div>`;
            }).join("");
        }
    }).catch(err => console.error(err));
}

document.addEventListener("DOMContentLoaded", () => {
    load();
    updateInterval = setInterval(load, 5000);
});