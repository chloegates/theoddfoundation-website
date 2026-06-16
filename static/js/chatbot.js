(function initAiChatbot() {
    const toggle = document.getElementById('ai-chatbot-toggle');
    const panel = document.getElementById('ai-chatbot-panel');
    const closeBtn = document.getElementById('ai-chatbot-close');
    const form = document.getElementById('ai-chatbot-form');
    const input = document.getElementById('ai-chatbot-input');
    const messagesEl = document.getElementById('ai-chatbot-messages');
    const subtitleEl = document.getElementById('ai-chatbot-subtitle');

    if (!toggle || !panel || !form || !input || !messagesEl) return;

    fetch('/api/ai-chat/status')
        .then(r => r.json())
        .then(data => {
            if (subtitleEl && data.openai_configured) {
                subtitleEl.textContent = `Powered by ${data.model || 'OpenAI'}`;
            }
        })
        .catch(() => {});

    let history = [];
    let loading = false;

    function appendMessage(text, role) {
        const el = document.createElement('div');
        el.className = `ai-chatbot-msg ai-chatbot-msg--${role}`;
        el.textContent = text;
        messagesEl.appendChild(el);
        messagesEl.scrollTop = messagesEl.scrollHeight;
        return el;
    }

    function setOpen(open) {
        panel.hidden = !open;
        toggle.classList.toggle('ai-chatbot-toggle--open', open);
        if (open) input.focus();
    }

    toggle.addEventListener('click', () => setOpen(panel.hidden));
    closeBtn.addEventListener('click', () => setOpen(false));

    form.addEventListener('submit', async e => {
        e.preventDefault();
        const message = input.value.trim();
        if (!message || loading) return;

        appendMessage(message, 'user');
        history.push({ role: 'user', content: message });
        input.value = '';

        const thinking = appendMessage('Thinking…', 'bot');
        thinking.classList.add('ai-chatbot-msg--typing');
        loading = true;

        try {
            const res = await fetch('/api/ai-chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message, history: history.slice(0, -1) }),
            });
            const data = await res.json();
            thinking.remove();

            if (!res.ok) {
                appendMessage(data.error || 'Something went wrong. Please try again.', 'bot');
                return;
            }

            appendMessage(data.reply, 'bot');
            history.push({ role: 'assistant', content: data.reply });
            if (history.length > 20) history = history.slice(-20);
        } catch {
            thinking.remove();
            appendMessage('Could not reach Odd Bot. Check your connection and try again.', 'bot');
        } finally {
            loading = false;
        }
    });
})();
