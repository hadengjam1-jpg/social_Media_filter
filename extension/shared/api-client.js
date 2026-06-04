/**
 * API 客户端 —— 与本地推理服务通信
 */
const API_URL = "http://127.0.0.1:5000/predict";
const BATCH_SIZE = 20;

/**
 * 批量预测评论毒性（含自动重试）
 * @param {string[]} texts
 * @param {number} [retries=2] 重试次数
 * @returns {Promise<Object[]>} 每条结果含 attack/region/race/gender/sarcasm + *_toxic
 */
async function predict(texts, retries = 2) {
  for (let attempt = 0; attempt <= retries; attempt++) {
    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texts }),
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      return (await res.json()).results;
    } catch (e) {
      if (attempt === retries) throw e;
      console.log(`[言论过滤] API 请求失败，${attempt + 1}s 后重试 (${attempt + 1}/${retries}):`, e.message);
      await new Promise((r) => setTimeout(r, 1000 * (attempt + 1)));
    }
  }
}
