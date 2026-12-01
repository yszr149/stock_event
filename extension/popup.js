let marketData = null;
let watchlist = new Set();
let selectedDate = "";
let activeTab = "splits";

const WEEKDAYS = ["日", "一", "二", "三", "四", "五", "六"];

function getLocalDateStr(date = new Date()) {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, "0");
  const d = String(date.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function formatSymbol(item) {
  const sym = (item.s || "").toUpperCase();
  if (!sym) return "";
  if (sym.endsWith(".US") || sym.endsWith(".HK")) return sym;
  const suffix = item.m === "HK" ? ".HK" : ".US";
  return `${sym}${suffix}`;
}

function getXueqiuUrl(item) {
  const raw = (item.s || "").toUpperCase().replace(/\.(US|HK)$/, "");
  return `https://xueqiu.com/S/${encodeURIComponent(raw)}`;
}

// Convert a market local time (hour, minute) in targetTZ to minutes from 00:00 in user's local timezone
function marketTimeToLocalMinutes(timeZone, hour, minute) {
  const now = new Date();
  const tzOffsetMin = getTimezoneOffsetMinutes(timeZone, now);
  const localOffsetMin = -now.getTimezoneOffset();
  let localMin = hour * 60 + minute + (localOffsetMin - tzOffsetMin);
  return ((localMin % 1440) + 1440) % 1440;
}

function getTimezoneOffsetMinutes(timeZone, date) {
  const utcDate = new Date(date.toLocaleString("en-US", { timeZone: "UTC" }));
  const tzDate = new Date(date.toLocaleString("en-US", { timeZone }));
  return Math.round((tzDate - utcDate) / 60000);
}

function addSegment(container, startMin, endMin, cls) {
  const draw = (s, e) => {
    const div = document.createElement("div");
    div.className = `seg ${cls}`;
    div.style.left = `${(s / 1440) * 100}%`;
    div.style.width = `${((e - s) / 1440) * 100}%`;
    container.appendChild(div);
  };
  if (startMin < endMin) {
    draw(startMin, endMin);
  } else {
    draw(startMin, 1440);
    draw(0, endMin);
  }
}

function renderTimeline() {
  const hkTrack = document.getElementById("hkTrack");
  const usTrack = document.getElementById("usTrack");
  hkTrack.innerHTML = "";
  usTrack.innerHTML = "";

  // HK: 09:30-12:00, 13:00-16:00
  addSegment(hkTrack, marketTimeToLocalMinutes("Asia/Hong_Kong", 9, 30), marketTimeToLocalMinutes("Asia/Hong_Kong", 12, 0), "hk");
  addSegment(hkTrack, marketTimeToLocalMinutes("Asia/Hong_Kong", 13, 0), marketTimeToLocalMinutes("Asia/Hong_Kong", 16, 0), "hk");

  // US Pre: 04:00-09:30, Regular: 09:30-16:00, After: 16:00-20:00
  addSegment(usTrack, marketTimeToLocalMinutes("America/New_York", 4, 0), marketTimeToLocalMinutes("America/New_York", 9, 30), "ext");
  addSegment(usTrack, marketTimeToLocalMinutes("America/New_York", 9, 30), marketTimeToLocalMinutes("America/New_York", 16, 0), "us");
  addSegment(usTrack, marketTimeToLocalMinutes("America/New_York", 16, 0), marketTimeToLocalMinutes("America/New_York", 20, 0), "ext");

  const now = new Date();
  const nowMin = now.getHours() * 60 + now.getMinutes();
  const pct = `${(nowMin / 1440) * 100}%`;

  [hkTrack, usTrack].forEach(t => {
    const line = document.createElement("div");
    line.className = "now-line";
    line.style.left = pct;
    t.appendChild(line);
  });

  // Status badge
  const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
  document.getElementById("tzInfo").textContent = `当前时区: ${tz}`;

  const statusBadge = document.getElementById("statusBadge");
  const isMarketOpen = (timeZone, ranges) => {
    const parts = new Intl.DateTimeFormat("en-US", {
      timeZone,
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hour12: false
    }).formatToParts(now);
    const map = Object.fromEntries(parts.map(p => [p.type, p.value]));
    if (map.weekday === "Sat" || map.weekday === "Sun") return false;
    const m = parseInt(map.hour, 10) * 60 + parseInt(map.minute, 10);
    return ranges.some(([s, e]) => m >= s && m < e);
  };

  const usOpen = isMarketOpen("America/New_York", [[570, 960]]);
  const hkOpen = isMarketOpen("Asia/Hong_Kong", [[570, 720], [780, 960]]);
  if (usOpen) {
    statusBadge.textContent = "美股盘中";
    statusBadge.className = "status-pill open";
  } else if (hkOpen) {
    statusBadge.textContent = "港股盘中";
    statusBadge.className = "status-pill open";
  } else {
    statusBadge.textContent = "休市 / 盘前盘后";
    statusBadge.className = "status-pill";
  }
}

function getMarketDayStatus(dateObj, dStr, market, holidays) {
  const wk = dateObj.getDay();
  if (wk === 0 || wk === 6) return "closed";
  const h = holidays[market]?.[dStr];
  if (h?.status === "closed") return "closed";
  if (h?.status === "half_day") return "half";
  return "open";
}

function renderDateStrip() {
  const strip = document.getElementById("dateStrip");
  strip.innerHTML = "";
  const today = new Date();
  const events = marketData?.events || {};
  const holidays = marketData?.holidays || { US: {}, HK: {} };
  const statusText = { open: "正常交易", half: "半日市", closed: "休市" };

  for (let i = 0; i < 14; i++) {
    const d = new Date(today);
    d.setDate(today.getDate() + i);
    const dStr = getLocalDateStr(d);
    if (!selectedDate && i === 0) selectedDate = dStr;

    const hkStatus = getMarketDayStatus(d, dStr, "HK", holidays);
    const usStatus = getMarketDayStatus(d, dStr, "US", holidays);
    const isBothClosed = hkStatus === "closed" && usStatus === "closed";

    const btn = document.createElement("button");
    btn.className = `day-btn ${selectedDate === dStr ? "active" : ""} ${isBothClosed ? "is-closed" : ""}`;
    const dayEv = events[dStr] || { dividends: [], splits: [] };

    btn.innerHTML = `
      <div class="wk">周${WEEKDAYS[d.getDay()]}</div>
      <div class="dt">${d.getMonth() + 1}/${d.getDate()}</div>
      <div class="mkt-tags">
        <span class="mtag ${hkStatus}" title="港股：${statusText[hkStatus]}">港</span>
        <span class="mtag ${usStatus}" title="美股：${statusText[usStatus]}">美</span>
      </div>
      <div class="day-dots">
        ${dayEv.splits.length ? '<i class="d-split" title="拆/合股"></i>' : ""}
        ${dayEv.dividends.length ? '<i class="d-div" title="分红"></i>' : ""}
      </div>
    `;
    btn.addEventListener("click", () => {
      selectedDate = dStr;
      renderDateStrip();
      renderEvents();
    });
    strip.appendChild(btn);
  }
}

function renderEvents() {
  const holidays = marketData?.holidays || { US: {}, HK: {} };
  const banner = document.getElementById("holidayBanner");
  const msgs = [];
  if (holidays.US?.[selectedDate]) {
    const h = holidays.US[selectedDate];
    msgs.push(`美股${h.status === "closed" ? "休市" : "半日市 (" + h.close + "收盘)"}: ${h.reason}`);
  }
  if (holidays.HK?.[selectedDate]) {
    const h = holidays.HK[selectedDate];
    msgs.push(`港股${h.status === "closed" ? "休市" : "半日市 (" + h.close + "收盘)"}: ${h.reason}`);
  }
  if (msgs.length) {
    banner.textContent = msgs.join(" | ");
    banner.classList.remove("hidden");
  } else {
    banner.classList.add("hidden");
  }

  const dayEv = marketData?.events?.[selectedDate] || { dividends: [], splits: [] };
  document.getElementById("splitsCount").textContent = dayEv.splits.length;
  document.getElementById("divCount").textContent = dayEv.dividends.length;

  const query = document.getElementById("searchInput").value.trim().toUpperCase();
  let list = (activeTab === "splits" ? dayEv.splits : dayEv.dividends).slice();

  if (query) {
    list = list.filter(item =>
      formatSymbol(item).includes(query) ||
      (item.n || "").toUpperCase().includes(query) ||
      (item.cn || "").toUpperCase().includes(query)
    );
  }

  const isWatched = (item) => {
    const raw = (item.s || "").toUpperCase();
    return watchlist.has(raw) || watchlist.has(formatSymbol(item));
  };

  // Pin watchlist items to top
  list.sort((a, b) => (isWatched(b) ? 1 : 0) - (isWatched(a) ? 1 : 0));

  const container = document.getElementById("eventList");
  container.innerHTML = "";
  if (!list.length) {
    container.innerHTML = `<div class="empty">${selectedDate} 暂无${activeTab === "splits" ? "拆/合股" : "分红"}数据</div>`;
    return;
  }

  for (const item of list) {
    const isPinned = isWatched(item);
    const displaySym = formatSymbol(item);
    const cnTag = item.cn ? `<span class="ev-cn" title="${item.cn}">${item.cn}</span>` : "";
    const el = document.createElement("div");
    el.className = `event-item ${isPinned ? "pinned" : ""}`;
    el.title = `点击在雪球查看 ${displaySym} 行情与简介`;

    if (activeTab === "splits") {
      el.innerHTML = `
        <div class="ev-left">
          <div class="ev-top">
            <span class="ev-sym">${isPinned ? "★ " : ""}${displaySym}</span>
            ${cnTag}
          </div>
          <div class="ev-name">${item.n || ""}</div>
        </div>
        <div class="ev-right">
          <div class="ev-val split">${item.ratio}</div>
          <div class="ev-pay">生效: ${item.pay || "-"} ↗</div>
        </div>
      `;
    } else {
      el.innerHTML = `
        <div class="ev-left">
          <div class="ev-top">
            <span class="ev-sym">${isPinned ? "★ " : ""}${displaySym}</span>
            ${cnTag}
          </div>
          <div class="ev-name">${item.n || ""}</div>
        </div>
        <div class="ev-right">
          <div class="ev-val">$${item.amt ?? "-"}</div>
          <div class="ev-pay">派息: ${item.pay || "-"} ↗</div>
        </div>
      `;
    }

    el.addEventListener("click", () => {
      window.open(getXueqiuUrl(item), "_blank");
    });
    container.appendChild(el);
  }
}

async function init() {
  renderTimeline();

  const syncRes = await chrome.storage.sync.get("watchlist");
  if (Array.isArray(syncRes.watchlist)) {
    watchlist = new Set(syncRes.watchlist.map(s => s.toUpperCase()));
    document.getElementById("watchlistInput").value = syncRes.watchlist.join(", ");
  }

  const localRes = await chrome.storage.local.get(["marketData", "lastSyncError"]);
  marketData = localRes.marketData;

  if (!marketData) {
    document.getElementById("updatedAt").textContent = "正在首次同步数据...";
    chrome.runtime.sendMessage({ type: "SYNC_NOW" }, (resp) => {
      if (resp?.ok) {
        marketData = resp.data;
        updateFooter();
        renderDateStrip();
        renderEvents();
      } else {
        document.getElementById("updatedAt").textContent = "同步失败：请先在 GitHub Actions 运行一次抓取任务";
      }
    });
  } else {
    updateFooter();
  }

  renderDateStrip();
  renderEvents();
}

function updateFooter() {
  const footer = document.querySelector(".footer");
  if (marketData?.updatedAt) {
    const dt = new Date(marketData.updatedAt).toLocaleString();
    footer.innerHTML = `<span>点击卡片跳雪球看盘</span><span id="updatedAt">更新于: ${dt}</span>`;
  }
}

// Event Listeners
document.querySelectorAll(".tab").forEach(btn => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    activeTab = btn.dataset.tab;
    renderEvents();
  });
});

document.getElementById("searchInput").addEventListener("input", renderEvents);

document.getElementById("watchlistBtn").addEventListener("click", () => {
  document.getElementById("watchlistPanel").classList.toggle("hidden");
});

document.getElementById("saveWatchlistBtn").addEventListener("click", async () => {
  const raw = document.getElementById("watchlistInput").value;
  const arr = raw.split(/[,，\s]+/).map(s => s.trim().toUpperCase()).filter(Boolean);
  watchlist = new Set(arr);
  await chrome.storage.sync.set({ watchlist: arr });
  document.getElementById("watchlistPanel").classList.add("hidden");
  renderEvents();
});

document.getElementById("refreshBtn").addEventListener("click", () => {
  const btn = document.getElementById("refreshBtn");
  btn.textContent = "同步中...";
  chrome.runtime.sendMessage({ type: "SYNC_NOW" }, (resp) => {
    btn.textContent = "↻ 刷新";
    if (resp?.ok) {
      marketData = resp.data;
      updateFooter();
      renderDateStrip();
      renderEvents();
    } else {
      document.getElementById("updatedAt").textContent = "同步失败，请检查网络或 data 分支是否已生成";
    }
  });
});

init();
