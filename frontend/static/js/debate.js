/**
 * AIDebate Frontend - Debate Interface
 * Handles topic selection, SSE streaming, and real-time updates
 */

const API_BASE = window.location.origin;

// State
let selectedTopic = null;
let debateId = null;
let currentRound = 0;
let proModelName = 'PRO';
let conModelName = 'CON';
let lastDebate = null;

// Slug -> display name (from backend config)
function modelDisplayName(slug) {
    if (!slug) return '—';
    const names = {
        'gpt-4o': 'GPT-4o',
        'gpt-4o-mini': 'GPT-4o Mini',
        'gpt-4.1': 'GPT-4.1',
        'claude-sonnet-3-7': 'Claude Sonnet 3.7',
        'claude-sonnet-4': 'Claude Sonnet 4',
        'claude-haiku-3-5': 'Claude Haiku 3.5',
        'claude-opus-4-5': 'Claude Opus 4.5',
        'llama-3.1-8b-instruct': 'Llama 3.1 8B Instruct',
        'llama-3.2-3b-instruct': 'Llama 3.2 3B Instruct',
        'llama-3.2-1b-instruct': 'Llama 3.2 1B Instruct',
        'mistral-small': 'Mistral Small',
        'mistral-medium': 'Mistral Medium',
        'mistral-small-24b': 'Mistral Small 24B',
        'deepseek-r1-distill-32b': 'DeepSeek R1 Distill 32B',
        'auto': 'Auto'
    };
    return names[slug] || slug.replace(/-/g, ' ');
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    loadPresetTopics();
    loadModelNames();
    setupEventListeners();
});

// Load PRO/CON model names from API and update UI
function setModelLabels(proLabel, conLabel) {
    const proEl = document.getElementById('battle-pro-model');
    const conEl = document.getElementById('battle-con-model');
    const arenaProEl = document.getElementById('arena-pro-model');
    const arenaConEl = document.getElementById('arena-con-model');
    if (proEl) proEl.textContent = proLabel;
    if (conEl) conEl.textContent = conLabel;
    if (arenaProEl) arenaProEl.textContent = proLabel;
    if (arenaConEl) arenaConEl.textContent = conLabel;
}

async function loadModelNames() {
    try {
        const response = await fetch(`${API_BASE}/health`);
        if (!response.ok) throw new Error('Health check failed');
        const data = await response.json();
        const models = data.models || {};
        const proSlug = models.pro;
        const conSlug = models.con;
        proModelName = proSlug ? modelDisplayName(proSlug) : 'PRO';
        conModelName = conSlug ? modelDisplayName(conSlug) : 'CON';
        setModelLabels(proModelName, conModelName);
    } catch (e) {
        proModelName = 'PRO';
        conModelName = 'CON';
        setModelLabels(proModelName, conModelName);
    }
}

// Load preset topics from API
async function loadPresetTopics() {
    try {
        const response = await fetch(`${API_BASE}/api/topics`);
        const data = await response.json();

        const container = document.getElementById('preset-topics');
        container.innerHTML = '';

        data.topics.forEach(topic => {
            const button = document.createElement('button');
            button.className = 'topic-btn px-4 py-3 text-left border-2 border-gray-200 rounded-lg hover:border-purple-500 hover:bg-purple-50 transition';
            button.textContent = topic;
            button.onclick = () => selectTopic(topic, button);
            container.appendChild(button);
        });
    } catch (error) {
        console.error('Error loading topics:', error);
    }
}

// Setup event listeners
function setupEventListeners() {
    const startBtn = document.getElementById('start-debate-btn');
    const customInput = document.getElementById('custom-topic');

    startBtn.addEventListener('click', startDebate);

    customInput.addEventListener('input', (e) => {
        if (e.target.value.trim()) {
            selectedTopic = e.target.value.trim();
            // Deselect preset topics
            document.querySelectorAll('.topic-btn').forEach(btn => {
                btn.classList.remove('border-purple-500', 'bg-purple-50');
            });
        }
    });
}

// Select a preset topic
function selectTopic(topic, button) {
    selectedTopic = topic;

    // Update UI
    document.querySelectorAll('.topic-btn').forEach(btn => {
        btn.classList.remove('border-purple-500', 'bg-purple-50');
    });
    button.classList.add('border-purple-500', 'bg-purple-50');

    // Clear custom input
    document.getElementById('custom-topic').value = '';
}

// Start debate
async function startDebate() {
    if (!selectedTopic) {
        alert('Please select or enter a topic!');
        return;
    }

    const startBtn = document.getElementById('start-debate-btn');
    startBtn.disabled = true;
    startBtn.textContent = '🎬 Creating debate...';

    try {
        // Create debate
        const response = await fetch(`${API_BASE}/api/debate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                topic: selectedTopic,
                custom: true
            })
        });

        const data = await response.json();
        debateId = data.debate_id;

        // Show debate arena
        document.getElementById('topic-selection').classList.add('hidden');
        document.getElementById('debate-arena').classList.remove('hidden');
        document.getElementById('debate-topic-display').textContent = selectedTopic;

        // Start streaming
        streamDebate(debateId);

    } catch (error) {
        console.error('Error starting debate:', error);
        alert('Failed to start debate. Please try again.');
        startBtn.disabled = false;
        startBtn.textContent = '🎭 Start Debate';
    }
}

// Stream debate events via SSE
function streamDebate(debateId) {
    const eventSource = new EventSource(`${API_BASE}/api/debate/${debateId}/stream`);

    eventSource.onmessage = (event) => {
        if (event.data === '[DONE]') {
            eventSource.close();
            return;
        }

        try {
            const data = JSON.parse(event.data);
            handleDebateEvent(data);
        } catch (error) {
            console.error('Error parsing event:', error);
        }
    };

    eventSource.onerror = (error) => {
        console.error('SSE error:', error);
        eventSource.close();
        updateStatus('Error: Connection lost', true);
    };
}

// Handle different debate events
function handleDebateEvent(event) {
    console.log('Event:', event.type, event);

    switch (event.type) {
        case 'debate_start':
            updateStatus('Debate starting...');
            break;

        case 'round_start':
            currentRound = event.round;
            document.getElementById('round-number').textContent = event.round;
            updateStatus(`Round ${event.round}: ${event.round_type}...`);
            clearRoundContent();
            break;

        case 'argument':
            displayArgument(event);
            break;

        case 'round_complete':
            updateStatus(`Round ${event.round} complete`);
            break;

        case 'moderator':
            displayModeratorComment(event.content);
            break;

        case 'judging_start':
            updateStatus('Judge is evaluating the debate...');
            break;

        case 'judging_complete':
            displayJudgeDecision(event);
            break;

        case 'debate_complete':
            updateStatus('Debate complete!');
            if (event.debate) {
                lastDebate = event.debate;
                displayAllRounds(event.debate);
            }
            break;

        case 'error':
            updateStatus(`Error: ${event.message}`, true);
            break;
    }
}

// Escape HTML so JSON or special chars don't break display
function escapeHtml(text) {
    if (text == null) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// If content looks like JSON, try to show just the argument text (backend may already do this)
function displayableContent(content) {
    if (typeof content !== 'string' || !content.trim()) return content;
    const s = content.trim();
    if (s.startsWith('{')) {
        try {
            const obj = JSON.parse(content);
            if (obj && typeof obj === 'object') {
                const arg = obj.parameters?.argument || obj.argument || obj.text || obj.content;
                if (typeof arg === 'string' && arg.trim()) return arg.trim();
            }
        } catch (e) { /* ignore */ }
    }
    return content;
}

// Display an argument
function displayArgument(event) {
    const position = event.position; // 'pro' or 'con'
    const contentEl = document.getElementById(`${position}-content`);
    const toolsEl = document.getElementById(`${position}-tools`);

    const text = displayableContent(event.content);
    contentEl.innerHTML = `<p class="typing-effect">${escapeHtml(text)}</p>`;

    // Display tool calls if any
    if (event.tool_calls && event.tool_calls.length > 0) {
        toolsEl.innerHTML = '';
        event.tool_calls.forEach(toolCall => {
            const badge = createToolCallBadge(toolCall);
            toolsEl.appendChild(badge);
        });
    }

    // Update latency indicator
    if (event.latency_ms) {
        const latencySpan = document.createElement('span');
        latencySpan.className = 'text-xs text-gray-500 mt-2 block';
        latencySpan.textContent = `⚡ ${event.latency_ms}ms`;
        contentEl.appendChild(latencySpan);
    }
}

// Create tool call badge
function createToolCallBadge(toolCall) {
    const div = document.createElement('div');
    div.className = 'tool-call-badge bg-blue-100 text-blue-800 text-xs px-3 py-1 rounded-full border border-blue-300';

    if (toolCall.result && toolCall.result.verified) {
        div.innerHTML = `
            🔍 Fact-checked: ${toolCall.result.confidence_percentage} confidence
            <span class="ml-1">${toolCall.result.verified ? '✓' : '?'}</span>
        `;
        div.title = toolCall.result.analysis;
    } else {
        div.textContent = '🔍 Fact-checking...';
    }

    return div;
}

// Display moderator commentary
function displayModeratorComment(content) {
    const section = document.getElementById('moderator-section');
    const contentEl = document.getElementById('moderator-content');

    contentEl.textContent = content;
    section.classList.remove('hidden');

    // Hide after 5 seconds
    setTimeout(() => {
        section.classList.add('hidden');
    }, 5000);
}

// Display judge decision
function displayJudgeDecision(event) {
    const section = document.getElementById('judge-section');
    section.classList.remove('hidden');

    // Winner announcement
    const winner = event.winner;
    const winnerEl = document.getElementById('winner-announcement');

    if (winner === 'pro') {
        winnerEl.innerHTML = `
            <div class="text-6xl mb-4">🏆</div>
            <h3 class="text-4xl font-bold text-green-600">PRO WINS!</h3>
            <p class="text-gray-600 mt-2">${proModelName} delivered the stronger arguments</p>
        `;
        // Confetti!
        confetti({
            particleCount: 100,
            spread: 70,
            origin: { y: 0.6 },
            colors: ['#22c55e', '#4ade80', '#86efac']
        });
    } else {
        winnerEl.innerHTML = `
            <div class="text-6xl mb-4">🏆</div>
            <h3 class="text-4xl font-bold text-red-600">CON WINS!</h3>
            <p class="text-gray-600 mt-2">${conModelName} delivered the stronger arguments</p>
        `;
        confetti({
            particleCount: 100,
            spread: 70,
            origin: { y: 0.6 },
            colors: ['#ef4444', '#f87171', '#fca5a5']
        });
    }

    // Reasoning
    document.getElementById('judge-reasoning').textContent = event.reasoning;

    // Scores
    displayScores('pro', event.pro_scores);
    displayScores('con', event.con_scores);

    // Update score displays
    const proTotal = Object.values(event.pro_scores).reduce((a, b) => a + b, 0);
    const conTotal = Object.values(event.con_scores).reduce((a, b) => a + b, 0);
    document.getElementById('pro-score').textContent = proTotal;
    document.getElementById('con-score').textContent = conTotal;

    // Best argument
    document.getElementById('best-argument').textContent = event.best_argument;
}

// Build and show all rounds responses; enable copy transcript
function displayAllRounds(debate) {
    const container = document.getElementById('all-rounds-responses');
    const copyBtn = document.getElementById('copy-transcript-btn');
    if (!container) return;
    const rounds = debate.rounds || [];
    if (rounds.length === 0) {
        container.innerHTML = '<p class="text-sm text-gray-500">No round data.</p>';
        return;
    }
    let html = '';
    let transcriptText = `Topic: ${debate.topic || ''}\n\n`;
    rounds.forEach((r, i) => {
        const rn = r.round_number != null ? r.round_number : i + 1;
        const proContent = (r.pro_argument && r.pro_argument.content) ? displayableContent(r.pro_argument.content) : '(none)';
        const conContent = (r.con_argument && r.con_argument.content) ? displayableContent(r.con_argument.content) : '(none)';
        html += `
            <div class="mb-4 p-3 bg-gray-50 rounded border border-gray-200">
                <h5 class="font-semibold text-gray-700 mb-2">Round ${rn}</h5>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm">
                    <div><span class="text-green-600 font-medium">PRO:</span><p class="text-gray-700 mt-1 whitespace-pre-wrap">${escapeHtml(proContent)}</p></div>
                    <div><span class="text-red-600 font-medium">CON:</span><p class="text-gray-700 mt-1 whitespace-pre-wrap">${escapeHtml(conContent)}</p></div>
                </div>
            </div>`;
        transcriptText += `--- Round ${rn} ---\nPRO: ${proContent}\n\nCON: ${conContent}\n\n`;
    });
    container.innerHTML = html;
    if (copyBtn) {
        copyBtn.classList.remove('hidden');
        copyBtn.onclick = () => {
            navigator.clipboard.writeText(transcriptText).then(() => { copyBtn.textContent = '✓ Copied!'; setTimeout(() => { copyBtn.textContent = '📋 Copy transcript'; }, 2000); }).catch(() => {});
        };
    }
}

// Display scores
function displayScores(position, scores) {
    const container = document.getElementById(`${position}-scores`);
    container.innerHTML = '';

    const scoreLabels = {
        logic: 'Logic',
        evidence: 'Evidence',
        persuasiveness: 'Persuasiveness',
        rebuttal_effectiveness: 'Rebuttal'
    };

    for (const [key, value] of Object.entries(scores)) {
        const label = scoreLabels[key] || key;
        const div = document.createElement('div');
        div.className = 'flex justify-between';
        div.innerHTML = `
            <span class="text-gray-600">${label}:</span>
            <span class="font-semibold">${value}/10</span>
        `;
        container.appendChild(div);
    }

    // Total
    const total = Object.values(scores).reduce((a, b) => a + b, 0);
    const totalDiv = document.createElement('div');
    totalDiv.className = 'flex justify-between pt-2 border-t border-gray-300 font-bold';
    totalDiv.innerHTML = `
        <span>Total:</span>
        <span>${total}/40</span>
    `;
    container.appendChild(totalDiv);
}

// Update status message
function updateStatus(message, isError = false) {
    const statusEl = document.getElementById('debate-status');
    statusEl.textContent = message;
    statusEl.className = isError ? 'text-sm text-red-600' : 'text-sm text-gray-600';
}

// Clear round content
function clearRoundContent() {
    document.getElementById('pro-content').innerHTML = '<p class="text-gray-400 italic">Waiting for argument...</p>';
    document.getElementById('con-content').innerHTML = '<p class="text-gray-400 italic">Waiting for argument...</p>';
    document.getElementById('pro-tools').innerHTML = '';
    document.getElementById('con-tools').innerHTML = '';
}
