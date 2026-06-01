/**
 * 屏蔽引擎 —— 状态指示器、用户设置、模糊/点击恢复
 */

// ============================================================
// 常量
// ============================================================

const BLUR_CLASS = "sf-blur";

const DIM_NAMES = {
  attack: "人身攻击",
  region: "地域歧视",
  race: "种族歧视",
  gender: "性别对立",
  sarcasm: "阴阳怪气",
};

// ============================================================
// CSS 样式表注入（取代内联 style，更高效）
// ============================================================

let _styleInjected = false;

function injectBlurStylesheet() {
  if (_styleInjected) return;
  _styleInjected = true;
  const style = document.createElement("style");
  style.textContent = `
    .${BLUR_CLASS} {
      filter: blur(6px) !important;
      cursor: pointer !important;
      transition: filter 0.2s ease;
    }
    .${BLUR_CLASS}:hover {
      filter: blur(4px) !important;
    }
  `;
  document.head.appendChild(style);
}

// ============================================================
// 指示器（右下角小圆点）
// ============================================================

let _badgeDot = null;
let _badgeLabel = null;

function createBadge() {
  injectBlurStylesheet();
  const badge = document.createElement("div");
  badge.style.cssText = `
    position:fixed;bottom:20px;right:20px;z-index:999999;
    background:rgba(0,0,0,0.8);color:#fff;padding:6px 12px;
    border-radius:16px;font-size:12px;font-family:monospace;
    pointer-events:none;display:flex;align-items:center;gap:6px;
  `;
  _badgeDot = document.createElement("span");
  _badgeDot.style.cssText =
    "width:8px;height:8px;border-radius:50%;display:inline-block;background:gray;";
  _badgeLabel = document.createElement("span");
  _badgeLabel.textContent = "待命中";

  badge.appendChild(_badgeDot);
  badge.appendChild(_badgeLabel);

  if (document.body) {
    document.body.appendChild(badge);
  } else {
    document.addEventListener("DOMContentLoaded", () =>
      document.body.appendChild(badge)
    );
  }
}

function setBadge(color, text) {
  if (!_badgeDot || !_badgeLabel) return;
  _badgeDot.style.background = color;
  _badgeLabel.textContent = text;
}

// ============================================================
// 设置
// ============================================================

const DEFAULT_SETTINGS = {
  attack: true,
  region: true,
  race: true,
  gender: true,
  sarcasm: false,
  threshold: 0.5,
};

async function loadSettings() {
  try {
    return await chrome.storage.sync.get(DEFAULT_SETTINGS);
  } catch (e) {
    return { ...DEFAULT_SETTINGS };
  }
}

function isToxic(pred, settings) {
  const threshold = settings.threshold ?? 0.5;
  for (const [key, val] of Object.entries(settings)) {
    if (key === "threshold") continue;
    if (val && (pred[key] ?? 0) > threshold) return true;
  }
  return false;
}

function getToxicDims(pred, settings = {}) {
  const threshold = settings.threshold ?? 0.5;
  return Object.keys(DIM_NAMES)
    .filter((k) => (pred[k] ?? 0) > threshold)
    .map((k) => DIM_NAMES[k]);
}

// ============================================================
// 模糊屏蔽
// ============================================================

/**
 * 对评论元素应用模糊屏蔽和点击恢复
 * @param {HTMLElement} el
 * @param {string[]} dimNames 触发的维度名列表
 * @param {WeakSet} approvedSet 已批准集合
 */
function applyBlur(el, dimNames, approvedSet) {
  el.classList.add(BLUR_CLASS);
  el.title = "检测到: " + dimNames.join("、") + "（点击查看）";
  el.addEventListener("click", function handler() {
    el.classList.remove(BLUR_CLASS);
    el.title = "";
    el.setAttribute("data-filter-approved", "1");
    approvedSet.add(el);
    el.removeEventListener("click", handler);
  });
}

/**
 * 检查元素或其祖先是否已被批准（点击恢复过）
 */
function isApproved(el, approvedSet) {
  if (approvedSet.has(el)) return true;
  let p = el.parentElement;
  for (let i = 0; i < 5 && p; i++) {
    if (approvedSet.has(p) || p.getAttribute("data-filter-approved") === "1") {
      approvedSet.add(el); // 缓存：祖先已批准 → 后代直接标记，避免重复向上查找
      return true;
    }
    p = p.parentElement;
  }
  return false;
}
