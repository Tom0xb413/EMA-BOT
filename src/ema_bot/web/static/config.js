/**
 * 配置页前端逻辑：加载 / 编辑 / 保存。
 * @author Tom
 * @since 2026-07-15
 */
(function () {
  const statusEl = document.getElementById("save-status");
  const symbolsList = document.getElementById("symbols-list");
  const notifiersList = document.getElementById("notifiers-list");
  const tplSymbol = document.getElementById("tpl-symbol");
  const tplNotifier = document.getElementById("tpl-notifier");

  let original = null;

  function setStatus(text, kind) {
    statusEl.textContent = text || "";
    statusEl.classList.remove("is-ok", "is-err");
    if (kind) statusEl.classList.add(kind);
  }

  function addSymbolRow(data) {
    const node = tplSymbol.content.cloneNode(true);
    const row = node.querySelector(".symbol-row");
    row.querySelector(".sym-name").value = (data && data.name) || "";
    row.querySelector(".sym-exchange").value = (data && data.exchange) || "binance";
    row.querySelector(".sym-symbol").value = (data && data.symbol) || "";
    row.querySelector(".btn-remove").addEventListener("click", () => row.remove());
    symbolsList.appendChild(node);
  }

  function addNotifierRow(data) {
    const node = tplNotifier.content.cloneNode(true);
    const row = node.querySelector(".notifier-row");
    row.querySelector(".ntf-enabled").checked = data ? !!data.enabled : true;
    row.querySelector(".ntf-webhook").value = (data && data.webhook_url) || "";
    row.querySelector(".ntf-mention").checked = !!(data && data.mention_all);
    notifiersList.appendChild(node);
  }

  function fillForm(cfg) {
    document.getElementById("scan_interval_seconds").value = cfg.scan_interval_seconds || 60;
    document.getElementById("log_level").value = cfg.log_level || "INFO";

    const st = cfg.strategy || {};
    document.getElementById("fast_period").value = st.fast_period || 50;
    document.getElementById("slow_period").value = st.slow_period || 100;
    document.getElementById("alert_on").value = st.alert_on || "both";
    document.getElementById("closed_candle_only").checked = st.closed_candle_only !== false;

    const selected = new Set(st.intervals || ["4h", "8h", "1d"]);
    document.querySelectorAll("#intervals input[type=checkbox]").forEach((el) => {
      el.checked = selected.has(el.value);
    });

    symbolsList.innerHTML = "";
    (cfg.symbols || []).forEach(addSymbolRow);
    if (!(cfg.symbols || []).length) addSymbolRow(null);

    notifiersList.innerHTML = "";
    const notifiers = (cfg.notifiers || []).filter((n) => !n.type || n.type === "wecom");
    if (notifiers.length) notifiers.forEach(addNotifierRow);
    else addNotifierRow({ enabled: true, webhook_url: "", mention_all: false });

    const web = cfg.web || {};
    document.getElementById("web_host").value = web.host || "127.0.0.1";
    document.getElementById("web_port").value = web.port || 8080;
    document.getElementById("web_enabled").checked = web.enabled !== false;
    document.getElementById("web_new_password").value = "";
  }

  function collectPayload() {
    const intervals = Array.from(
      document.querySelectorAll("#intervals input[type=checkbox]:checked")
    ).map((el) => el.value);

    const symbols = Array.from(document.querySelectorAll(".symbol-row")).map((row) => ({
      name: row.querySelector(".sym-name").value.trim(),
      exchange: row.querySelector(".sym-exchange").value,
      symbol: row.querySelector(".sym-symbol").value.trim(),
    }));

    const notifiers = Array.from(document.querySelectorAll(".notifier-row")).map((row) => ({
      type: "wecom",
      enabled: row.querySelector(".ntf-enabled").checked,
      webhook_url: row.querySelector(".ntf-webhook").value.trim(),
      mention_all: row.querySelector(".ntf-mention").checked,
    }));

    const web = Object.assign({}, (original && original.web) || {}, {
      enabled: document.getElementById("web_enabled").checked,
      host: document.getElementById("web_host").value.trim(),
      port: Number(document.getElementById("web_port").value),
    });
    const newPassword = document.getElementById("web_new_password").value;
    if (newPassword) web.new_password = newPassword;

    return {
      scan_interval_seconds: Number(document.getElementById("scan_interval_seconds").value),
      log_level: document.getElementById("log_level").value,
      state_file: (original && original.state_file) || "data/state.json",
      strategy: {
        fast_period: Number(document.getElementById("fast_period").value),
        slow_period: Number(document.getElementById("slow_period").value),
        intervals: intervals,
        alert_on: document.getElementById("alert_on").value,
        closed_candle_only: document.getElementById("closed_candle_only").checked,
      },
      symbols: symbols,
      notifiers: notifiers,
      web: web,
    };
  }

  async function loadConfig() {
    setStatus("加载中…");
    const res = await fetch("/api/config", { credentials: "same-origin" });
    if (res.status === 401) {
      window.location.href = "/login";
      return;
    }
    if (!res.ok) {
      setStatus("加载失败", "is-err");
      return;
    }
    original = await res.json();
    fillForm(original);
    setStatus("");
  }

  async function saveConfig() {
    const payload = collectPayload();
    setStatus("保存中…");
    const res = await fetch("/api/config", {
      method: "PUT",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok || !data.ok) {
      setStatus(data.error || "保存失败", "is-err");
      return;
    }
    setStatus("已保存", "is-ok");
    document.getElementById("web_new_password").value = "";
    await loadConfig();
  }

  document.getElementById("btn-add-symbol").addEventListener("click", () => addSymbolRow(null));
  document.getElementById("btn-save").addEventListener("click", saveConfig);
  loadConfig();
})();
