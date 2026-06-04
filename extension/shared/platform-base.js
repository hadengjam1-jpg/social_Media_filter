/**
 * PlatformAdapter —— 各平台适配器基类
 *
 * 每个平台（知乎/微博/B站/…）实现一个子类，覆盖提取评论、
 * 获取文本、响应点击等方法。main.js 通过多态调用，与具体平台解耦。
 */
class PlatformAdapter {
  /** 平台名称（用于日志和显示） */
  name() {
    throw new Error("必须实现 name()");
  }

  /** 从页面提取所有评论 DOM 元素 */
  extractComments() {
    throw new Error("必须实现 extractComments()");
  }

  /** 从评论元素中提取纯文本（传给模型） */
  getText(el) {
    return el.textContent.trim().substring(0, 500);
  }

  /** 用户点击已屏蔽评论以查看原文时的额外行为 */
  onReveal(el) {
    // 默认无额外行为
  }

  /** MutationObserver 配置 */
  observerConfig() {
    return {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["style", "class"],
    };
  }

  /** 判断一次 DOM 变更是否值得触发重新扫描 */
  shouldRescan(mutations) {
    return true;
  }

  /** 可选：针对评论按钮点击的强力扫描（如知乎内嵌评论区） */
  forceScan() {
    return null; // null = 不支持
  }

  /** 判断点击事件是否与评论区展开相关 → 触发延迟重扫 */
  isCommentClick(e) {
    return false;
  }

  /** 评论点击后的重扫延迟（毫秒） */
  getClickRescanDelays() {
    return [600, 1500, 3000];
  }

  /** 导出所有评论到控制台（用于标注采集） */
  dumpComments(comments) {
    console.log(
      `========== 导出 ${comments.length} 条评论 ==========`
    );
    comments.forEach((el, i) => {
      const t = this.getText(el)
        .replace(/\t/g, " ")
        .replace(/\n/g, " ");
      console.log(`${t}\t0\t0\t0\t0\t0`);
    });
    console.log(`========== 共 ${comments.length} 条 ==========`);
  }
}
