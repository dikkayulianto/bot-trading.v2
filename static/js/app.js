// Global state
let botRunning = false;
let mt5Connected = false;

// Format numbers as currency
function formatCurrency(val) {
    return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(val);
}

// Fetch general server and account status
async function updateStatus() {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();
        
        botRunning = data.bot_running;
        mt5Connected = data.mt5_connected;
        
        // Update badges
        const botStatus = document.getElementById("bot-status-val");
        if (botRunning) {
            botStatus.innerText = "Running";
            botStatus.className = "status-badge running";
            document.getElementById("btn-start-bot").style.display = "none";
            document.getElementById("btn-stop-bot").style.display = "inline-flex";
        } else {
            botStatus.innerText = "Stopped";
            botStatus.className = "status-badge stopped";
            document.getElementById("btn-start-bot").style.display = "inline-flex";
            document.getElementById("btn-stop-bot").style.display = "none";
        }
        
        const mt5Status = document.getElementById("mt5-status-val");
        if (mt5Connected) {
            mt5Status.innerText = "Connected";
            mt5Status.className = "status-badge running";
        } else {
            mt5Status.innerText = "Disconnected";
            mt5Status.className = "status-badge stopped";
        }
        
        // Update account stats
        if (document.getElementById("mt5-login")) document.getElementById("mt5-login").innerText = data.login || "-";
        if (document.getElementById("mt5-company-val")) document.getElementById("mt5-company-val").innerText = data.company || "MT5 Demo";
        if (document.getElementById("mt5-balance")) document.getElementById("mt5-balance").innerText = formatCurrency(data.balance);
        if (document.getElementById("mt5-equity")) document.getElementById("mt5-equity").innerText = formatCurrency(data.equity);
        
        const floatingEl = document.getElementById("mt5-floating");
        if (floatingEl) {
            const floatVal = data.floating_profit || 0.0;
            floatingEl.innerText = (floatVal >= 0 ? "+" : "") + floatVal.toFixed(2) + " USD";
            floatingEl.style.color = floatVal >= 0 ? "#10b981" : "#ef4444";
        }
        
        // Update open positions table
        const positionsTable = document.getElementById("positions-table-body");
        positionsTable.innerHTML = "";
        
        if (data.positions && data.positions.length > 0) {
            data.positions.forEach(p => {
                const tr = document.createElement("tr");
                tr.innerHTML = `
                    <td><strong>${p.ticket}</strong></td>
                    <td>${p.symbol}</td>
                    <td><span class="trade-badge ${p.type.toLowerCase()}">${p.type}</span></td>
                    <td>${p.volume.toFixed(2)}</td>
                    <td>${p.price_open.toFixed(5)}</td>
                    <td>${p.price_current.toFixed(5)}</td>
                    <td>${p.sl.toFixed(5)}</td>
                    <td>${p.tp.toFixed(5)}</td>
                    <td style="color: ${p.profit >= 0 ? '#10b981' : '#ef4444'}; font-weight: bold;">
                        ${p.profit >= 0 ? '+' : ''}${p.profit.toFixed(2)}
                    </td>
                `;
                positionsTable.appendChild(tr);
            });
        } else {
            positionsTable.innerHTML = `
                <tr>
                    <td colspan="9" style="text-align: center; color: var(--text-secondary); padding: 2rem;">
                        Tidak ada posisi terbuka saat ini.
                    </td>
                </tr>
            `;
        }
    } catch (err) {
        console.error("Error fetching status:", err);
    }
}

// Global analysis cache to avoid inline stringify issues
let latestAnalysisCache = {};

// Fetch latest AI-ML joint analyses
async function updateAnalysis() {
    try {
        const response = await fetch('/api/latest-ai-analysis');
        const data = await response.json();
        latestAnalysisCache = data;
        
        const tableBody = document.getElementById("analysis-table-body");
        if (!tableBody) return;
        
        tableBody.innerHTML = "";
        
        const defaultSymbols = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD"];
        const dataKeys = Object.keys(data);
        const symbols = dataKeys.length > 0 ? Array.from(new Set([...defaultSymbols, ...dataKeys])) : defaultSymbols;
        symbols.forEach(symbol => {
            const tr = document.createElement("tr");
            const info = data[symbol];
            
            if (info) {
                // Determine direction text and styling
                let aiBadgeClass = "trade-badge hold";
                if (info.ai_recommendation === "BUY") aiBadgeClass = "trade-badge buy";
                if (info.ai_recommendation === "SELL") aiBadgeClass = "trade-badge sell";
                if (info.ai_recommendation === "ERROR") aiBadgeClass = "trade-badge error";
                
                let mlBadgeClass = "trade-badge hold";
                if (info.ml_prediction === "UP") mlBadgeClass = "trade-badge buy";
                if (info.ml_prediction === "DOWN") mlBadgeClass = "trade-badge sell";
                if (info.ml_prediction === "ERROR") mlBadgeClass = "trade-badge error";
                
                tr.innerHTML = `
                    <td><strong>${symbol}</strong></td>
                    <td><span class="${aiBadgeClass}">${info.ai_recommendation}</span></td>
                    <td>${info.ai_confidence}%</td>
                    <td><span class="${mlBadgeClass}">${info.ml_prediction}</span></td>
                    <td>${info.ml_probability}%</td>
                    <td>${info.support.toFixed(5)}</td>
                    <td>${info.resistance.toFixed(5)}</td>
                    <td><small>${info.timestamp}</small></td>
                    <td>
                        <button class="btn" style="padding: 0.35rem 0.75rem; font-size: 0.8rem; background: var(--card-border);" 
                                onclick="showAnalysisDetails('${symbol}')">
                            <i class="fa-solid fa-magnifying-glass"></i> Detail
                        </button>
                    </td>
                `;
            } else {
                tr.innerHTML = `
                    <td><strong>${symbol}</strong></td>
                    <td colspan="7" style="color: var(--text-secondary); text-align: center;">Belum dianalisis</td>
                    <td>
                        <button class="btn" style="padding: 0.35rem 0.75rem; font-size: 0.8rem; background: var(--card-border);" disabled>
                            Detail
                        </button>
                    </td>
                `;
            }
            tableBody.appendChild(tr);
        });
    } catch (err) {
        console.error("Error fetching analysis:", err);
    }
}

// Show report details modal/panel
function showAnalysisDetails(symbol) {
    const info = latestAnalysisCache[symbol];
    if (!info) return;
    
    const reportBox = document.getElementById("report-details-box");
    if (!reportBox) return;
    
    const titleEl = document.getElementById("report-pair-title");
    if (titleEl) {
        titleEl.innerText = `Laporan Gabungan AI + ML (${symbol})`;
    }
    
    let aiClass = info.ai_recommendation === 'BUY' ? 'buy' : (info.ai_recommendation === 'SELL' ? 'sell' : 'hold');
    let mlClass = info.ml_prediction === 'UP' ? 'buy' : (info.ml_prediction === 'DOWN' ? 'sell' : 'hold');
    
    let detailHtml = `
        <div style="margin-bottom: 1rem; border-bottom: 1px solid var(--card-border); padding-bottom: 1rem; display: flex; gap: 2rem; flex-wrap: wrap;">
            <div><strong>AI Recommendation:</strong> <span class="trade-badge ${aiClass}">${info.ai_recommendation}</span> (${info.ai_confidence}%)</div>
            <div><strong>ML Prediction:</strong> <span class="trade-badge ${mlClass}">${info.ml_prediction}</span> (${info.ml_probability}%)</div>
            <div><strong>Support:</strong> ${info.support.toFixed(5)}</div>
            <div><strong>Resistance:</strong> ${info.resistance.toFixed(5)}</div>
        </div>
        <div style="font-size: 0.95rem; line-height: 1.6; color: #d1d5db;">
            ${info.analysis}
        </div>
    `;
    reportBox.innerHTML = detailHtml;
    reportBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// Start Trading Bot
async function startBot() {
    try {
        const response = await fetch('/api/start', { method: 'POST' });
        const result = await response.json();
        addConsoleLog(result.message, "info");
        updateStatus();
    } catch (err) {
        addConsoleLog("Gagal mengaktifkan bot: " + err, "error");
    }
}

// Stop Trading Bot
async function stopBot() {
    try {
        const response = await fetch('/api/stop', { method: 'POST' });
        const result = await response.json();
        addConsoleLog(result.message, "warning");
        updateStatus();
    } catch (err) {
        addConsoleLog("Gagal menghentikan bot: " + err, "error");
    }
}

// Manual Bulk Trigger Analysis
async function requestAllAIAnalysis() {
    const btn = document.getElementById("btn-ai-all");
    const btnText = document.getElementById("ai-all-btn-text");
    const btnSpinner = document.getElementById("ai-all-btn-spinner");
    
    btn.disabled = true;
    btnSpinner.style.display = "inline-block";
    btnText.innerText = "Menganalisis (AI+ML)...";
    addConsoleLog("Memicu analisis bulk AI-ML paralel dengan jeda 3 detik...", "info");
    
    try {
        const response = await fetch('/api/ai-analysis-all', { method: 'POST' });
        const result = await response.json();
        
        if (result.status === 'success') {
            addConsoleLog(result.message, "info");
            updateAnalysis();
        } else {
            addConsoleLog("Analisis bulk gagal: " + result.message, "error");
        }
    } catch (err) {
        addConsoleLog("Sistem Error: " + err, "error");
    } finally {
        btn.disabled = false;
        btnSpinner.style.display = "none";
        btnText.innerText = "Analisis Semua Pair";
    }
}

// Save dynamic configs
async function saveConfig(event) {
    event.preventDefault();
    
    const symbols = document.getElementById("cfg-symbols") ? document.getElementById("cfg-symbols").value : "";
    const timeframe = document.getElementById("cfg-timeframe") ? document.getElementById("cfg-timeframe").value : "M15";
    const lot_size = document.getElementById("cfg-lot").value;
    const sl_pips = document.getElementById("cfg-sl").value;
    const tp_pips = document.getElementById("cfg-tp").value;
    const ema_fast = document.getElementById("cfg-ema-fast") ? document.getElementById("cfg-ema-fast").value : 9;
    const ema_slow = document.getElementById("cfg-ema-slow") ? document.getElementById("cfg-ema-slow").value : 21;
    const rsi_period = document.getElementById("cfg-rsi-period") ? document.getElementById("cfg-rsi-period").value : 14;
    const loop_interval_seconds = document.getElementById("cfg-interval") ? document.getElementById("cfg-interval").value : 10;
    const rsi_overbought = document.getElementById("cfg-rsi-ob") ? document.getElementById("cfg-rsi-ob").value : 70;
    const rsi_oversold = document.getElementById("cfg-rsi-os") ? document.getElementById("cfg-rsi-os").value : 30;
    const strategy_mode = document.getElementById("cfg-mode") ? document.getElementById("cfg-mode").value : "COMBINED_AI_ML";
    const min_confidence = document.getElementById("cfg-min-conf").value;
    const min_probability = document.getElementById("cfg-min-prob").value;
    const magic_number = document.getElementById("cfg-magic").value;
    const gemini_api_key = document.getElementById("cfg-api-key").value;
    const groq_api_key = document.getElementById("cfg-groq-key").value;
    
    const payload = {
        symbols, timeframe, lot_size, sl_pips, tp_pips, ema_fast, ema_slow, rsi_period, loop_interval_seconds, rsi_overbought, rsi_oversold, strategy_mode, min_confidence, min_probability, magic_number, gemini_api_key, groq_api_key
    };
    
    try {
        const response = await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const result = await response.json();
        if (result.status === 'success') {
            addConsoleLog(result.message, "info");
            alert(result.message);
        } else {
            addConsoleLog("Gagal menyimpan config: " + result.message, "error");
        }
    } catch (err) {
        addConsoleLog("Sistem Error menyimpan config: " + err, "error");
    }
}

// Active Chart Symbol
let currentChartSymbol = "EURUSD";

// Toggle Sidebar Collapse/Expand
function toggleSidebar() {
    const mainGrid = document.querySelector(".main-grid");
    const toggleIcon = document.getElementById("sidebar-toggle-icon");
    if (!mainGrid) return;
    
    mainGrid.classList.toggle("sidebar-collapsed");
    const isCollapsed = mainGrid.classList.contains("sidebar-collapsed");
    
    if (toggleIcon) {
        toggleIcon.className = isCollapsed ? "fa-solid fa-outdent" : "fa-solid fa-bars";
    }
    
    localStorage.setItem("sidebar_collapsed", isCollapsed ? "true" : "false");
}

// Switch Chart Pair Tabs
function switchChartPair(symbol, btnElement) {
    currentChartSymbol = symbol;
    
    // Update active tab buttons
    document.querySelectorAll(".pair-tab").forEach(tab => tab.classList.remove("active"));
    if (btnElement) {
        btnElement.classList.add("active");
    }
    
    loadTradingViewChart(symbol);
}

// Render TradingView Candlestick Widgets simultaneously
function loadAllFourCharts() {
    const pairs = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "XAUUSD"];
    
    if (typeof TradingView === "undefined") {
        console.error("TradingView library not loaded.");
        return;
    }
    
    pairs.forEach(symbol => {
        const containerId = "tradingview-chart-" + symbol;
        const container = document.getElementById(containerId);
        if (!container) return;
        
        container.innerHTML = "";
        const widgetId = "tv_widget_" + symbol + "_" + Math.random().toString(36).substring(7);
        const widgetDiv = document.createElement("div");
        widgetDiv.id = widgetId;
        widgetDiv.style.height = "100%";
        widgetDiv.style.width = "100%";
        container.appendChild(widgetDiv);
        
        const tvSymbol = symbol === "XAUUSD" ? "OANDA:XAUUSD" : "FX:" + symbol;
        
        new TradingView.widget({
            "autosize": true,
            "symbol": tvSymbol,
            "interval": "15",
            "timezone": "Etc/UTC",
            "theme": "dark",
            "style": "1", // Candlestick style
            "locale": "en",
            "toolbar_bg": "#0b0e17",
            "enable_publishing": false,
            "hide_top_toolbar": false,
            "hide_legend": false,
            "save_image": false,
            "container_id": widgetId
        });
    });
}

// Fetch and render real-time backend terminal logs
async function updateLogs() {
    try {
        const response = await fetch('/api/logs');
        const data = await response.json();
        
        const consoleBox = document.getElementById("console-log-box");
        if (!consoleBox || !data.logs || data.logs.length === 0) return;
        
        const isScrolledToBottom = consoleBox.scrollHeight - consoleBox.clientHeight <= consoleBox.scrollTop + 50;
        
        consoleBox.innerHTML = "";
        data.logs.forEach(logLine => {
            const row = document.createElement("div");
            row.className = "console-row";
            if (logLine.includes("ERROR")) row.className += " error";
            else if (logLine.includes("WARNING")) row.className += " warning";
            else row.className += " info";
            
            row.innerText = logLine;
            consoleBox.appendChild(row);
        });
        
        if (isScrolledToBottom) {
            consoleBox.scrollTop = consoleBox.scrollHeight;
        }
    } catch (err) {
        console.error("Error fetching logs:", err);
    }
}

// Clear console panel
function clearConsoleLog() {
    const consoleBox = document.getElementById("console-log-box");
    if (consoleBox) {
        consoleBox.innerHTML = "";
    }
}

// Add logs dynamically to Console Panel
function addConsoleLog(message, type = "info") {
    const consoleBox = document.getElementById("console-log-box");
    if (!consoleBox) return;
    
    const timestamp = new Date().toLocaleTimeString();
    const row = document.createElement("div");
    row.className = `console-row ${type}`;
    row.innerHTML = `[${timestamp}] - ${type.toUpperCase()} - ${message}`;
    
    consoleBox.appendChild(row);
    consoleBox.scrollTop = consoleBox.scrollHeight;
}

// Initialize loops
document.addEventListener("DOMContentLoaded", () => {
    updateStatus();
    updateAnalysis();
    updateLogs();
    
    // Restore sidebar state
    if (localStorage.getItem("sidebar_collapsed") === "true") {
        const mainGrid = document.querySelector(".main-grid");
        const toggleIcon = document.getElementById("sidebar-toggle-icon");
        if (mainGrid) mainGrid.classList.add("sidebar-collapsed");
        if (toggleIcon) toggleIcon.className = "fa-solid fa-outdent";
    }
    
    // Load 4 initial candlestick charts simultaneously
    loadAllFourCharts();
    
    // Add default welcome console log
    addConsoleLog("Sistem trading gabungan AI-ML diaktifkan. Siap memproses data.", "info");
    
    // Start interval loops
    setInterval(updateStatus, 2000);
    setInterval(updateAnalysis, 5000);
    setInterval(updateLogs, 1500);
    
    // Bind form submit
    const form = document.getElementById("settings-form");
    if (form) {
        form.addEventListener("submit", saveConfig);
    }
});
