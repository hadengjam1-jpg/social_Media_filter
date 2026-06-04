/**
 * ============================================================
 * 社交媒体言论过滤 — 统一入口
 *
 * 1. 检测当前平台 → 实例化对应适配器
 * 2. 编排：扫描 → 提取 → 预测 → 屏蔽
 * 3. 监听 DOM 变化 / 点击 / 快捷键
 * ============================================================
 */
console.log("[言论过滤] 插件已加载");

// ============================================================
// 平台注册表
// ※ 各平台适配器在自己的文件中自行注册（见 platforms/*.js）
// ============================================================

function detectPlatform() {
  const hostname = window.location.hostname;
  const registry = typeof PLATFORM_REGISTRY !== "undefined" ? PLATFORM_REGISTRY : [];
  for (const entry of registry) {
    if (hostname.includes(entry.host)) {
      return new entry.adapter();
    }
  }
  return null;
}

// ============================================================
// 初始化
// ============================================================

const adapter = detectPlatform();
createBadge();

if (!adapter) {
  console.log(`[言论过滤] 当前平台不支持: ${location.hostname}`);
  setBadge("#95a5a6", "不支持");
  // 等以后加了对应适配器自动生效
  throw new Error("unsupported platform"); // 阻止后续执行（content script 不会影响页面）
}

console.log(`[言论过滤] 当前平台: ${adapter.name()}`);

// ============================================================
// 状态
// ============================================================

let processed = new WeakSet();
const approved = new WeakSet();
initBlurRemoval(approved);
let predicting = false;

// 当前页面统计（供 popup 查询）
let stats = { processed: 0, blocked: 0 };

// ============================================================
// 核心流程
// ============================================================

async function processAll(comments) {
  if (predicting) return;
  predicting = true;

  try {
    const settings = await loadSettings();
    let totalBlocked = 0;

    for (let i = 0; i < comments.length; i += BATCH_SIZE) {
      const batch = comments.slice(i, i + BATCH_SIZE);
      const texts = batch.map((el) => adapter.getText(el));

      let results;
      try {
        results = await predict(texts);
      } catch (e) {
        console.log("[言论过滤] API 断连:", e.message);
        setBadge("#e74c3c", "API断");
        return;
      }

      results.forEach((pred, j) => {
        const el = batch[j];

        // 已批准的跳过
        if (isApproved(el, approved)) {
          console.log(`  ✓ ${pred.text?.substring(0, 50)} (已批准)`);
          return;
        }

        const toxic = isToxic(pred, settings);
        console.log(`  ${toxic ? "🚫" : "✓"} ${pred.text?.substring(0, 50)}`);

        if (toxic) {
          const dims = getToxicDims(pred, settings);
          applyBlur(el, dims, approved);
          adapter.onReveal(el);
          totalBlocked++;
        }
      });
    }

    stats.processed += comments.length;
    stats.blocked += totalBlocked;
    syncStatsToStorage();

    console.log(
      `[言论过滤] ✅ 完成: ${comments.length} 条, 🚫屏蔽 ${totalBlocked} 条`
    );
    setBadge("#2ecc71", "运行中");
  } finally {
    predicting = false;
  }
}

async function scanAndProcess() {
  let all = [];
  try {
    all = adapter.extractComments();
  } catch (e) {
    console.log("[言论过滤] 提取异常:", e.message);
    setBadge("#e74c3c", "异常");
    return;
  }

  if (all.length === 0) {
    setBadge("#e74c3c", "无评论");
    return;
  }

  const fresh = all.filter(
    (el) => !processed.has(el) && !isApproved(el, approved)
  );
  if (fresh.length === 0) {
    setBadge("#95a5a6", "运行中");
    return;
  }

  fresh.forEach((el) => processed.add(el));

  console.log(
    `[言论过滤] 🆕 新评论: ${fresh.length} 条 (总共 ${all.length} 条)`
  );
  fresh.slice(0, 5).forEach((el, i) => {
    console.log(`  [${i}] ${adapter.getText(el).substring(0, 80)}`);
  });
  if (fresh.length > 5) console.log(`  ... 还有 ${fresh.length - 5} 条`);

  setBadge("#f1c40f", "扫描中");
  await processAll(fresh);
}

// ============================================================
// 触发时机
// ============================================================

// 首屏
setTimeout(() => scanAndProcess(), 600);
setTimeout(() => scanAndProcess(), 2000);
setTimeout(() => scanAndProcess(), 5000); // 评论区延迟加载的平台（小红书等）

// DOM 变化（增量处理：只关注新增节点，过滤纯属性变化）
const mo = new MutationObserver((mutations) => {
  if (!mutations.some((m) => m.addedNodes.length > 0)) return;
  if (!adapter.shouldRescan(mutations)) return;
  if (mo._t) clearTimeout(mo._t);
  mo._t = setTimeout(() => scanAndProcess(), 500);
});
mo.observe(document.body, adapter.observerConfig());

// 适配器自定义重试事件（B站等需要延迟等待 shadow DOM 渲染的平台）
window.addEventListener("_bilibili_retry", () => {
  console.log(`[言论过滤] 适配器请求重扫`);
  if (mo._t) clearTimeout(mo._t);
  mo._t = setTimeout(() => scanAndProcess(), 100);
});

// 滚动触发（懒加载评论区：B站/小红书等）
let lastScrollCheck = 0;
window.addEventListener("scroll", () => {
  const now = Date.now();
  if (now - lastScrollCheck < 1000) return; // 1 秒节流
  lastScrollCheck = now;

  // 当用户滚动到页面 30% 以下（评论区通常在底部）
  const scrollRatio = window.scrollY / (document.documentElement.scrollHeight - window.innerHeight);
  if (scrollRatio < 0.3) return;

  // 让适配器决定是否需要重扫
  if (adapter.shouldRescan()) {
    console.log(`[言论过滤] 滚动触发重扫`);
    if (mo._t) clearTimeout(mo._t);
    mo._t = setTimeout(() => scanAndProcess(), 100);
  }
}, { passive: true });

// 评论区展开点击
let lastCommentClick = 0;
document.addEventListener("click", (e) => {
  if (!adapter.isCommentClick(e)) return;

  const now = Date.now();
  if (now - lastCommentClick < 800) return;
  lastCommentClick = now;

  console.log("[言论过滤] 检测到评论按钮点击，强制重扫");

  // 强力扫描（适配器提供特定策略）或常规扫描
  const delays = adapter.getClickRescanDelays();
  delays.forEach((ms) => {
    setTimeout(() => {
      console.log(`[言论过滤] 重扫 (${ms}ms)`);
      const forceResult = adapter.forceScan();
      if (forceResult && forceResult.length > 0) {
        // 适配器有专属强力扫描结果
        const fresh = forceResult.filter(
          (el) => !isApproved(el, approved) && !processed.has(el)
        );
        if (fresh.length === 0) {
          console.log(
            `[言论过滤] CommentContent 无新评论 (共 ${forceResult.length} 条)`
          );
          return;
        }
        console.log(
          `[言论过滤] 🆕 CommentContent 新评论: ${fresh.length} 条`
        );
        fresh.forEach((el) => processed.add(el));
        fresh.slice(0, 3).forEach((el, i) =>
          console.log(`  [${i}] ${adapter.getText(el).substring(0, 80)}`)
        );
        setBadge("#f1c40f", "扫描中");
        processAll(fresh);
      } else {
        // 没有强力扫描 → 常规扫描
        scanAndProcess();
      }
    }, ms);
  });
});

// ============================================================
// Popup 通信：保存统计到 storage（供 popup 读取）
// ============================================================

function syncStatsToStorage() {
  try {
    chrome.storage.local.set({ filterStats: { processed: stats.processed, blocked: stats.blocked } });
  } catch (e) {
    // storage 写入失败不影响核心功能
  }
}

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  if (msg.type === "getStats") {
    sendResponse(stats);
  }
});

// ============================================================
// 快捷键
// ============================================================

document.addEventListener("keydown", (e) => {
  if (e.altKey && e.shiftKey && e.key === "F") {
    e.preventDefault();
    console.log("[言论过滤] 手动触发扫描");
    scanAndProcess();
  }
  if (e.altKey && e.shiftKey && e.key === "Z") {
    e.preventDefault();
    console.log("[言论过滤] 🔄 清空记录，重新处理");
    processed = new WeakSet();
    stats = { processed: 0, blocked: 0 };
    syncStatsToStorage();
    if (typeof adapter.reset === "function") adapter.reset();
    scanAndProcess();
  }
  if (e.altKey && e.shiftKey && e.key === "X") {
    e.preventDefault();
    const all = adapter.extractComments();
    adapter.dumpComments(all);
  }
});
