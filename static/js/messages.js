const IDENTITY_KEY = 'odd-dm-identity';

function getIdentity() {
    try {
        return JSON.parse(localStorage.getItem(IDENTITY_KEY) || 'null');
    } catch {
        return null;
    }
}

function saveIdentity(name, role) {
    localStorage.setItem(IDENTITY_KEY, JSON.stringify({ name, role }));
}

function isOwnMessage(msg, identity) {
    if (!identity || msg.sender_role === 'coordinator') return false;
    return (
        msg.sender_role === identity.role &&
        msg.sender_name.toLowerCase() === identity.name.toLowerCase()
    );
}

function applyBubbleSides(container, identity) {
    container.querySelectorAll('.dm-bubble-wrap').forEach(wrap => {
        if (wrap.querySelector('.dm-system')) {
            wrap.classList.add('dm-bubble-wrap--system');
            return;
        }
        const name = wrap.dataset.senderName;
        const role = wrap.dataset.senderRole;
        const mine = identity && role === identity.role && name.toLowerCase() === identity.name.toLowerCase();
        wrap.classList.toggle('dm-bubble-wrap--mine', mine);
        wrap.classList.toggle('dm-bubble-wrap--theirs', !mine);
    });
}

function appendMessage(msg, container, identity) {
    if (container.querySelector(`[data-id="${msg.id}"]`)) return;

    const wrap = document.createElement('div');
    wrap.className = `dm-bubble-wrap role-${msg.sender_role}`;
    wrap.dataset.id = msg.id;
    wrap.dataset.senderName = msg.sender_name;
    wrap.dataset.senderRole = msg.sender_role;

    if (msg.sender_role === 'coordinator') {
        wrap.classList.add('dm-bubble-wrap--system');
        wrap.innerHTML = `<div class="dm-system">${escapeHtml(msg.message)}</div>`;
    } else {
        const mine = isOwnMessage(msg, identity);
        wrap.classList.add(mine ? 'dm-bubble-wrap--mine' : 'dm-bubble-wrap--theirs');
        const time = msg.created_at.slice(11, 16);
        wrap.innerHTML = `
            <div class="dm-bubble">
                <p></p>
                <time>${time}</time>
            </div>
        `;
        wrap.querySelector('p').textContent = msg.message;
    }

    container.appendChild(wrap);
    container.scrollTop = container.scrollHeight;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function initChatView() {
    const container = document.getElementById('dm-messages');
    const form = document.getElementById('dm-form');
    const input = document.getElementById('dm-input');
    const identityBar = document.getElementById('dm-identity-bar');
    const nameInput = document.getElementById('dm-name');
    const roleSelect = document.getElementById('dm-role');
    const identitySave = document.getElementById('dm-identity-save');

    if (!container || !form) return;

    const threadId = container.dataset.threadId;
    let lastMessageId = 0;

    container.querySelectorAll('.dm-bubble-wrap').forEach(el => {
        const id = parseInt(el.dataset.id, 10);
        if (id > lastMessageId) lastMessageId = id;
    });

    function refreshIdentityUI() {
        const identity = getIdentity();
        if (identity) {
            identityBar.hidden = true;
            if (nameInput) nameInput.value = identity.name;
            if (roleSelect) roleSelect.value = identity.role;
        } else {
            identityBar.hidden = false;
        }
        applyBubbleSides(container, identity);
    }

    refreshIdentityUI();
    container.scrollTop = container.scrollHeight;

    identitySave?.addEventListener('click', () => {
        const name = nameInput.value.trim();
        const role = roleSelect.value;
        if (!name) {
            nameInput.focus();
            return;
        }
        saveIdentity(name, role);
        refreshIdentityUI();
    });

    function pollMessages() {
        fetch(`/api/messages/${threadId}?since=${lastMessageId}`)
            .then(r => r.json())
            .then(data => {
                data.messages.forEach(msg => {
                    appendMessage(msg, container, getIdentity());
                    if (msg.id > lastMessageId) lastMessageId = msg.id;
                });
            })
            .catch(() => {});
    }

    setInterval(pollMessages, 3000);

    form.addEventListener('submit', e => {
        e.preventDefault();
        const current = getIdentity();
        if (!current) {
            identityBar.hidden = false;
            nameInput?.focus();
            return;
        }

        const message = input.value.trim();
        if (!message) return;

        fetch(`/api/messages/${threadId}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                sender_name: current.name,
                sender_role: current.role,
                message,
            }),
        })
            .then(r => r.json())
            .then(data => {
                if (data.success) {
                    input.value = '';
                    pollMessages();
                }
            })
            .catch(() => {});
    });
}

document.addEventListener('DOMContentLoaded', initChatView);
