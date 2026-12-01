const DATA_URL = "https://raw.githubusercontent.com/yszr149/stock_event/data/data/market_data.json";

async function syncData() {
  try {
    const res = await fetch(`${DATA_URL}?t=${Date.now()}`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    await chrome.storage.local.set({ marketData: data, lastSyncError: null });
    return data;
  } catch (e) {
    console.error("Sync failed:", e);
    await chrome.storage.local.set({ lastSyncError: String(e) });
    return null;
  }
}

function getMarketClock(timeZone) {
  const now = new Date();
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false
  }).formatToParts(now);

  const map = Object.fromEntries(parts.map(p => [p.type, p.value]));
  const dateStr = `${map.year}-${map.month}-${map.day}`;
  const isWeekend = map.weekday === "Sat" || map.weekday === "Sun";
  const minutes = parseInt(map.hour, 10) * 60 + parseInt(map.minute, 10);
  return { dateStr, isWeekend, minutes };
}

async function updateBadge() {
  const { marketData } = await chrome.storage.local.get("marketData");
  const holidays = marketData?.holidays || { US: {}, HK: {} };

  const us = getMarketClock("America/New_York");
  const hk = getMarketClock("Asia/Hong_Kong");

  const usHoliday = holidays.US?.[us.dateStr];
  const hkHoliday = holidays.HK?.[hk.dateStr];

  const usCloseMin = usHoliday?.status === "half_day" ? 13 * 60 : 16 * 60;
  const isUsOpen = !us.isWeekend && usHoliday?.status !== "closed" && us.minutes >= 570 && us.minutes < usCloseMin;

  const hkAfternoonOpen = hkHoliday?.status !== "half_day" && hk.minutes >= 780 && hk.minutes < 960;
  const isHkOpen = !hk.isWeekend && hkHoliday?.status !== "closed" && ((hk.minutes >= 570 && hk.minutes < 720) || hkAfternoonOpen);

  if (isUsOpen) {
    chrome.action.setBadgeText({ text: "US" });
    chrome.action.setBadgeBackgroundColor({ color: "#16a34a" });
  } else if (isHkOpen) {
    chrome.action.setBadgeText({ text: "HK" });
    chrome.action.setBadgeBackgroundColor({ color: "#2563eb" });
  } else {
    chrome.action.setBadgeText({ text: "" });
  }
}

chrome.runtime.onInstalled.addListener(() => {
  syncData().then(updateBadge);
  chrome.alarms.create("syncData", { periodInMinutes: 360 });
  chrome.alarms.create("updateBadge", { periodInMinutes: 1 });
});

chrome.runtime.onStartup.addListener(() => {
  syncData().then(updateBadge);
});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "syncData") syncData().then(updateBadge);
  if (alarm.name === "updateBadge") updateBadge();
});

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (msg.type === "SYNC_NOW") {
    syncData().then(async (data) => {
      await updateBadge();
      sendResponse({ ok: Boolean(data), data });
    });
    return true;
  }
});
