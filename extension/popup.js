const DIMS = [
  { key: "attack",  name: "人身攻击" },
  { key: "region",  name: "地域歧视" },
  { key: "race",    name: "种族歧视" },
  { key: "gender",  name: "性别对立" },
  { key: "sarcasm", name: "阴阳怪气" },
];

const PLATFORM_NAMES = {
  "zhihu.com": "知乎",
  "weibo.com": "微博",
  "xiaohongshu.com": "小红书",
  "tieba.baidu.com": "百度贴吧",
  "bilibili.com": "哔哩哔哩",
  "kuaishou.com": "快手",
  "douyin.com": "抖音",
};

const defaults = { attack:true, region:true, race:true, gender:true, sarcasm:false, threshold:0.5 };

async function init() {
  // 显示当前站点
  const siteEl = document.getElementById("site");
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    const url = tab?.url || "";
    const hostname = new URL(url).hostname;
    const name = Object.entries(PLATFORM_NAMES).find(([h]) => hostname.includes(h))?.[1] || hostname;
    siteEl.textContent = `📍 ${name}`;

    // 请求当前页面的统计
    requestStats(tab.id);
  } catch {
    siteEl.textContent = "📍 未知";
  }

  // 加载设置
  const settings = await chrome.storage.sync.get(defaults);

  // 渲染敏感度滑块
  renderThreshold(settings);

  // 渲染维度开关
  renderDims(settings);
}

function renderThreshold(settings) {
  const slider = document.getElementById("thresholdSlider");
  const value = document.getElementById("thresholdValue");

  slider.value = settings.threshold;
  value.textContent = settings.threshold.toFixed(1);

  slider.addEventListener("input", async () => {
    const val = parseFloat(slider.value);
    value.textContent = val.toFixed(1);
    await chrome.storage.sync.set({ threshold: val });
  });
}

function renderDims(settings) {
  const container = document.getElementById("dims");
  DIMS.forEach((d) => {
    const label = document.createElement("label");
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = settings[d.key];
    cb.addEventListener("change", async () => {
      await chrome.storage.sync.set({ [d.key]: cb.checked });
    });
    label.appendChild(cb);
    label.appendChild(document.createTextNode(d.name));
    container.appendChild(label);
  });
}

async function requestStats(tabId) {
  // 先尝试从 storage 读取（最可靠）
  try {
    const result = await chrome.storage.local.get("filterStats");
    if (result.filterStats) {
      document.getElementById("statsProcessed").textContent = result.filterStats.processed ?? 0;
      document.getElementById("statsBlocked").textContent = result.filterStats.blocked ?? 0;
      return;
    }
  } catch {
    // storage 读取失败，继续尝试 messaging
  }

  // 备用：通过消息通道实时拉取
  try {
    const response = await chrome.tabs.sendMessage(tabId, { type: "getStats" });
    if (response) {
      document.getElementById("statsProcessed").textContent = response.processed ?? 0;
      document.getElementById("statsBlocked").textContent = response.blocked ?? 0;
    }
  } catch {
    // content script 未加载，保留 "--"
  }
}

init();
