function drawImpactChart(canvas, claimed, available) {
    if (!canvas) return;

    const ctx = canvas.getContext('2d');
    const dpr = window.devicePixelRatio || 1;
    const rect = canvas.getBoundingClientRect();

    canvas.width = rect.width * dpr;
    canvas.height = rect.height * dpr;
    ctx.scale(dpr, dpr);

    const width = rect.width;
    const height = rect.height;
    const padding = { top: 20, right: 20, bottom: 40, left: 50 };
    const chartW = width - padding.left - padding.right;
    const chartH = height - padding.top - padding.bottom;

    ctx.clearRect(0, 0, width, height);

    const labels = ['Claimed', 'Available'];
    const values = [claimed, available];
    const colors = ['#4A5759', '#B0C4B1'];
    const maxVal = Math.max(...values, 1);
    const barWidth = chartW / values.length * 0.5;
    const gap = chartW / values.length;

    values.forEach((val, i) => {
        const barH = (val / maxVal) * chartH;
        const x = padding.left + gap * i + (gap - barWidth) / 2;
        const y = padding.top + chartH - barH;

        ctx.fillStyle = colors[i];
        ctx.beginPath();
        ctx.roundRect(x, y, barWidth, barH, 6);
        ctx.fill();

        ctx.fillStyle = '#4A5759';
        ctx.font = '600 14px "Kumbh Sans", sans-serif';
        ctx.textAlign = 'center';
        ctx.fillText(val, x + barWidth / 2, y - 8);

        ctx.fillStyle = '#6E7C7E';
        ctx.font = '12px "Kumbh Sans", sans-serif';
        ctx.fillText(labels[i], x + barWidth / 2, height - 12);
    });

    ctx.strokeStyle = '#DEDBD2';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(padding.left, padding.top + chartH);
    ctx.lineTo(padding.left + chartW, padding.top + chartH);
    ctx.stroke();
}

function formatChatTime(isoString) {
    return isoString.slice(0, 16).replace('T', ' ');
}

function appendChatMessage(msg, container) {
    if (container.querySelector(`[data-id="${msg.id}"]`)) return;

    const el = document.createElement('div');
    el.className = `chat-message role-${msg.sender_role}`;
    el.dataset.id = msg.id;
    el.innerHTML = `
        <div class="chat-meta">
            <span class="chat-sender">${msg.sender_name}</span>
            <span class="chat-role">${msg.sender_role}</span>
            <span class="chat-time">${formatChatTime(msg.created_at)}</span>
        </div>
        <p class="chat-text"></p>
    `;
    el.querySelector('.chat-text').textContent = msg.message;
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
}

function initChat() {
    const container = document.getElementById('chat-messages');
    const form = document.getElementById('chat-form');
    if (!container || !form) return;

    let lastMessageId = 0;
    const existing = container.querySelectorAll('.chat-message');
    existing.forEach(el => {
        const id = parseInt(el.dataset.id, 10);
        if (id > lastMessageId) lastMessageId = id;
    });

    container.scrollTop = container.scrollHeight;

    const savedName = localStorage.getItem('odd-chat-name');
    const savedRole = localStorage.getItem('odd-chat-role');
    const nameInput = document.getElementById('chat-name');
    const roleSelect = document.getElementById('chat-role');
    if (savedName && nameInput) nameInput.value = savedName;
    if (savedRole && roleSelect) roleSelect.value = savedRole;

    function pollChat() {
        fetch(`/api/chat?since=${lastMessageId}`)
            .then(r => r.json())
            .then(messages => {
                messages.forEach(msg => {
                    appendChatMessage(msg, container);
                    if (msg.id > lastMessageId) lastMessageId = msg.id;
                });
            })
            .catch(() => {});
    }

    setInterval(pollChat, 3000);

    form.addEventListener('submit', e => {
        e.preventDefault();
        const name = document.getElementById('chat-name').value.trim();
        const role = document.getElementById('chat-role').value;
        const input = document.getElementById('chat-input');
        const message = input.value.trim();
        if (!name || !message) return;

        localStorage.setItem('odd-chat-name', name);
        localStorage.setItem('odd-chat-role', role);

        fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ sender_name: name, sender_role: role, message }),
        })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    input.value = '';
                    pollChat();
                }
            })
            .catch(() => {});
    });
}

function updateDashboardMetrics(data) {
    const fields = {
        'total-pounds': data.total_pounds,
        'meals-created': data.meals_created,
        'co2-saved': data.co2_saved,
        'partner-count': data.partner_count,
        'total-claimed': data.total_claimed,
        'total-available': data.total_available,
        'impact-pounds': data.total_pounds,
        'impact-meals': data.meals_created,
        'impact-co2': data.co2_saved,
    };

    Object.entries(fields).forEach(([id, value]) => {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    });

    const barFields = {
        'bar-pounds': Math.min(data.total_pounds, 100),
        'bar-meals': Math.min(data.meals_created, 100),
        'bar-co2': Math.min(data.co2_saved, 100),
        'bar-partners': Math.min(data.partner_count * 20, 100),
    };

    Object.entries(barFields).forEach(([id, pct]) => {
        const el = document.getElementById(id);
        if (el) el.style.width = pct + '%';
    });

    const chart = document.getElementById('impact-chart');
    if (chart) {
        drawImpactChart(chart, data.total_claimed, data.total_available);
    }
}

document.addEventListener('DOMContentLoaded', () => {
    const chart = document.getElementById('impact-chart');

    if (typeof initialMetrics !== 'undefined') {
        updateDashboardMetrics(initialMetrics);
    }

    if (chart || document.getElementById('metrics-grid')) {
        setInterval(() => {
            fetch('/api/metrics')
                .then(r => r.json())
                .then(updateDashboardMetrics)
                .catch(() => {});

            if (document.getElementById('surplus-map')) {
                refreshMap();
            }
        }, 5000);
    }

    if (typeof mapCenter !== 'undefined' && document.getElementById('surplus-map')) {
        surplusMap = initSurplusMap(mapCenter, typeof mapBounds !== 'undefined' ? mapBounds : null);
        initLocationSearch();
        if (typeof initialMapData !== 'undefined') {
            updateSurplusMap(initialMapData);
        }
    }

    initChat();

    const expirationInput = document.getElementById('expiration_time');
    if (expirationInput) {
        const tomorrow = new Date();
        tomorrow.setDate(tomorrow.getDate() + 1);
        expirationInput.min = tomorrow.toISOString().slice(0, 16);
    }
});
