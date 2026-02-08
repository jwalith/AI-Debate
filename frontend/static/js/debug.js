/**
 * DebugLens Dashboard
 * Real-time monitoring of Concentrate API performance
 */

const API_BASE = window.location.origin;

let latencyChart = null;
let costChart = null;

// Initialize dashboard
document.addEventListener('DOMContentLoaded', () => {
    initCharts();
    loadAllData();

    // Auto-refresh every 30 seconds
    setInterval(refreshData, 30000);
});

// Initialize Chart.js charts
function initCharts() {
    // Latency Chart
    const latencyCtx = document.getElementById('latency-chart').getContext('2d');
    latencyChart = new Chart(latencyCtx, {
        type: 'bar',
        data: {
            labels: [],
            datasets: [{
                label: 'Avg Latency (ms)',
                data: [],
                backgroundColor: 'rgba(147, 51, 234, 0.6)',
                borderColor: 'rgba(147, 51, 234, 1)',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Milliseconds'
                    }
                }
            }
        }
    });

    // Cost Chart
    const costCtx = document.getElementById('cost-chart').getContext('2d');
    costChart = new Chart(costCtx, {
        type: 'pie',
        data: {
            labels: [],
            datasets: [{
                data: [],
                backgroundColor: [
                    'rgba(239, 68, 68, 0.8)',
                    'rgba(34, 197, 94, 0.8)',
                    'rgba(59, 130, 246, 0.8)',
                    'rgba(251, 146, 60, 0.8)',
                    'rgba(168, 85, 247, 0.8)',
                ]
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom'
                }
            }
        }
    });
}

// Load all dashboard data
async function loadAllData() {
    await Promise.all([
        loadSummary(),
        loadMetrics(),
        loadStreamingHealth(),
        loadAnomalies(),
        loadLogs(false)
    ]);
}

// Refresh all data
async function refreshData() {
    console.log('Refreshing dashboard...');
    await loadAllData();
}

// Load summary statistics
async function loadSummary() {
    try {
        const response = await fetch(`${API_BASE}/api/debug/summary?since_hours=24`);
        const data = await response.json();

        document.getElementById('total-requests').textContent = data.total_requests || 0;
        document.getElementById('success-rate').textContent = `${data.success_rate_percent || 0}%`;
        document.getElementById('total-cost').textContent = `$${data.total_cost_usd || 0}`;
        document.getElementById('tool-calls').textContent = data.total_tool_calls || 0;

    } catch (error) {
        console.error('Error loading summary:', error);
    }
}

// Load model metrics
async function loadMetrics() {
    try {
        const response = await fetch(`${API_BASE}/api/debug/metrics?since_hours=24`);
        const data = await response.json();

        if (!data.models || Object.keys(data.models).length === 0) {
            document.getElementById('model-table-body').innerHTML = `
                <tr>
                    <td colspan="6" class="px-6 py-4 text-center text-gray-500">
                        No data yet. Run some debates to see metrics!
                    </td>
                </tr>
            `;
            return;
        }

        // Update table
        updateModelTable(data.models);

        // Update charts
        updateLatencyChart(data.models);
        updateCostChart(data.models);

    } catch (error) {
        console.error('Error loading metrics:', error);
    }
}

// Update model performance table
function updateModelTable(models) {
    const tbody = document.getElementById('model-table-body');
    tbody.innerHTML = '';

    for (const [modelName, metrics] of Object.entries(models)) {
        const row = document.createElement('tr');
        row.className = 'hover:bg-gray-50';

        const errorRateClass = metrics.error_rate > 10 ? 'text-red-600' :
                               metrics.error_rate > 5 ? 'text-yellow-600' :
                               'text-green-600';

        row.innerHTML = `
            <td class="px-6 py-4 whitespace-nowrap text-sm font-medium text-gray-900">
                ${modelName}
            </td>
            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                ${metrics.total_requests}
            </td>
            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                ${metrics.avg_latency_ms.toFixed(0)}ms
            </td>
            <td class="px-6 py-4 whitespace-nowrap text-sm ${errorRateClass} font-semibold">
                ${metrics.error_rate.toFixed(1)}%
            </td>
            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                $${metrics.total_cost.toFixed(4)}
            </td>
            <td class="px-6 py-4 whitespace-nowrap text-sm text-gray-600">
                ${metrics.total_tool_calls}
            </td>
        `;

        tbody.appendChild(row);
    }
}

// Update latency chart
function updateLatencyChart(models) {
    const labels = [];
    const data = [];

    for (const [modelName, metrics] of Object.entries(models)) {
        labels.push(modelName.length > 20 ? modelName.substring(0, 17) + '...' : modelName);
        data.push(metrics.avg_latency_ms);
    }

    latencyChart.data.labels = labels;
    latencyChart.data.datasets[0].data = data;
    latencyChart.update();
}

// Update cost chart
function updateCostChart(models) {
    const labels = [];
    const data = [];

    for (const [modelName, metrics] of Object.entries(models)) {
        if (metrics.total_cost > 0) {
            labels.push(modelName.length > 20 ? modelName.substring(0, 17) + '...' : modelName);
            data.push(metrics.total_cost);
        }
    }

    costChart.data.labels = labels;
    costChart.data.datasets[0].data = data;
    costChart.update();
}

// Load streaming health
async function loadStreamingHealth() {
    try {
        const response = await fetch(`${API_BASE}/api/debug/streaming-health`);
        const data = await response.json();

        const container = document.getElementById('streaming-health');

        if (!data.models || Object.keys(data.models).length === 0) {
            container.innerHTML = '<p class="text-gray-500 col-span-3">No streaming data yet</p>';
            return;
        }

        container.innerHTML = '';

        for (const [modelName, health] of Object.entries(data.models)) {
            const card = document.createElement('div');
            card.className = 'border border-gray-200 rounded-lg p-4';

            const statusClass = health.status === 'good' ? 'status-good' :
                               health.status === 'degraded' ? 'status-degraded' :
                               'status-poor';

            card.innerHTML = `
                <div class="flex items-center justify-between mb-2">
                    <h4 class="font-semibold text-gray-800">${modelName}</h4>
                    <span class="${statusClass} status-dot"></span>
                </div>
                <div class="space-y-1 text-sm text-gray-600">
                    <div class="flex justify-between">
                        <span>Avg Chunk Delay:</span>
                        <span class="font-semibold">${health.avg_chunk_delay_ms.toFixed(1)}ms</span>
                    </div>
                    <div class="flex justify-between">
                        <span>Worst Delay:</span>
                        <span class="font-semibold">${health.worst_chunk_delay_ms}ms</span>
                    </div>
                    <div class="flex justify-between">
                        <span>Interruptions:</span>
                        <span class="font-semibold">${health.total_interruptions}</span>
                    </div>
                    <div class="flex justify-between">
                        <span>Health Score:</span>
                        <span class="font-semibold ${health.health_score > 80 ? 'text-green-600' : health.health_score > 60 ? 'text-yellow-600' : 'text-red-600'}">
                            ${health.health_score}/100
                        </span>
                    </div>
                </div>
            `;

            container.appendChild(card);
        }

    } catch (error) {
        console.error('Error loading streaming health:', error);
    }
}

// Load anomalies
async function loadAnomalies() {
    try {
        const response = await fetch(`${API_BASE}/api/debug/anomalies`);
        const data = await response.json();

        const container = document.getElementById('anomalies-list');

        if (!data.anomalies || data.anomalies.length === 0) {
            container.innerHTML = `
                <div class="text-center py-8 text-gray-500">
                    <div class="text-4xl mb-2">✅</div>
                    <p>No anomalies detected - API is running smoothly!</p>
                </div>
            `;
            return;
        }

        container.innerHTML = '';

        data.anomalies.forEach(anomaly => {
            const div = document.createElement('div');
            const severityClass = anomaly.severity === 'high' ? 'border-red-500 bg-red-50' :
                                 anomaly.severity === 'medium' ? 'border-yellow-500 bg-yellow-50' :
                                 'border-blue-500 bg-blue-50';

            div.className = `border-l-4 ${severityClass} p-4 mb-3 rounded`;
            div.innerHTML = `
                <div class="flex justify-between items-start">
                    <div>
                        <h4 class="font-semibold text-gray-800">${anomaly.type.replace(/_/g, ' ').toUpperCase()}</h4>
                        <p class="text-sm text-gray-600 mt-1">${anomaly.description}</p>
                        <p class="text-xs text-gray-500 mt-2">${new Date(anomaly.timestamp).toLocaleString()}</p>
                    </div>
                    <span class="px-2 py-1 text-xs font-semibold rounded ${
                        anomaly.severity === 'high' ? 'bg-red-200 text-red-800' :
                        anomaly.severity === 'medium' ? 'bg-yellow-200 text-yellow-800' :
                        'bg-blue-200 text-blue-800'
                    }">
                        ${anomaly.severity.toUpperCase()}
                    </span>
                </div>
            `;

            container.appendChild(div);
        });

    } catch (error) {
        console.error('Error loading anomalies:', error);
    }
}

// Load API logs
async function loadLogs(errorsOnly = false) {
    try {
        const url = `${API_BASE}/api/debug/logs?limit=50&errors_only=${errorsOnly}`;
        const response = await fetch(url);
        const data = await response.json();

        const container = document.getElementById('logs-container');

        if (!data.logs || data.logs.length === 0) {
            container.innerHTML = `
                <div class="text-center py-8 text-gray-500">
                    <p>${errorsOnly ? 'No errors logged' : 'No logs yet'}</p>
                </div>
            `;
            return;
        }

        container.innerHTML = '';

        data.logs.forEach(log => {
            const div = document.createElement('div');
            div.className = `p-3 rounded ${log.error_occurred ? 'bg-red-50 border border-red-200' : 'bg-gray-50 border border-gray-200'}`;

            const timestamp = new Date(log.timestamp).toLocaleString();

            div.innerHTML = `
                <div class="flex justify-between items-start text-sm">
                    <div class="flex-1">
                        <span class="font-semibold ${log.error_occurred ? 'text-red-700' : 'text-gray-700'}">${log.model}</span>
                        <span class="text-gray-500 mx-2">•</span>
                        <span class="text-gray-600">${log.role || 'unknown'}</span>
                        ${log.total_time ? `<span class="text-gray-500 mx-2">•</span><span class="text-gray-600">${log.total_time}ms</span>` : ''}
                        ${log.estimated_cost ? `<span class="text-gray-500 mx-2">•</span><span class="text-purple-600">$${log.estimated_cost.toFixed(4)}</span>` : ''}
                        ${log.tool_calls_made > 0 ? `<span class="text-gray-500 mx-2">•</span><span class="text-blue-600">🔧 ${log.tool_calls_made}</span>` : ''}
                    </div>
                    <span class="text-xs text-gray-500">${timestamp}</span>
                </div>
                ${log.error_message ? `<div class="mt-2 text-xs text-red-600">${log.error_message}</div>` : ''}
            `;

            container.appendChild(div);
        });

    } catch (error) {
        console.error('Error loading logs:', error);
    }
}
