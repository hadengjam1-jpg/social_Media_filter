# 社交媒体言论过滤 — 浏览器扩展

## 一句话

打开知乎等网站 → 自动找出有害评论 → 模糊掉 → 点击可查看原文

## 怎么用

1. 确保本地推理服务在运行：`python server.py`（项目根目录）
2. 浏览器加载本文件夹 (`edge://extensions` → 开发人员模式 → 加载解压缩的扩展)
3. 打开知乎，右下角指示灯变绿即正常工作

## 目录结构

```
extension/
├── manifest.json           # 插件注册信息：权限、匹配哪些网站、加载哪些脚本
├── main.js                 # 入口：检测当前网站 → 创建适配器 → 启动扫描循环
│
├── shared/                 # 通用模块（所有平台共用，一般不需要改）
│   ├── platform-base.js    #   适配器基类，定义 extractComments / getText 等接口
│   ├── api-client.js       #   调用本地模型 API（POST /predict，批量发送）
│   └── blur-engine.js      #   屏蔽引擎：右下角指示灯、用户设置、模糊评论、点击恢复
│
├── platforms/              # 各平台适配器（每个网站一个文件，互不干扰）
│   └── zhihu.js            #   知乎适配器（4 种 DOM 提取策略 + 评论区强力重扫）
│
├── popup.html              # 点击插件图标弹出的设置窗口（HTML 骨架）
├── popup.js                # 设置窗口的逻辑（显示当前站点、渲染维度开关）
└── README.md               # 本文件 —— 扩展说明
```

## 工作流程

```
用户打开知乎页面
       │
manifest.json 检测 URL 匹配 → 注入脚本到页面
       │
main.js 启动：
  1. 检测当前网站 → 从 PLATFORM_REGISTRY 找到对应的适配器（如 ZhihuAdapter）
  2. 创建右下角指示灯（灰色 = 待命）
  3. 首次扫描（600ms / 2000ms 各一次）
       ↓
  4. adapter.extractComments()  →  在 DOM 中找出所有评论元素
  5. 过滤已处理过的 → 分批提取文本 → predict(texts) 发送到本地模型
       ↓
  6. 模型返回每个维度概率 → isToxic() 判断是否屏蔽
  7. 有害评论 → applyBlur() 加模糊 + 绑定点击恢复
  8. 更新指示灯（绿色 = 完成，数字 = 屏蔽数）
       │
  ─── 持续监听 ───
  │
  ├─ MutationObserver  → DOM 有变化 → 重新提取新评论
  ├─ 点击监听           → 检测到评论按钮点击 → 延迟重扫
  └─ 键盘快捷键         → Alt+Shift+F 手动扫描
                         → Alt+Shift+Z 清空重扫
                         → Alt+Shift+X 导出评论
```

## 怎么加新平台

两步完成，不需要改动 `main.js` 的核心逻辑：

### 第一步：写适配器

在 `platforms/` 下新建文件，实现 `extractComments()` 即可：

```javascript
// platforms/weibo.js
class WeiboAdapter extends PlatformAdapter {
  name() { return "微博"; }

  extractComments() {
    // 在这里写你怎么在微博页面找到评论 DOM 元素
    // 返回 HTMLElement 数组
    return document.querySelectorAll('[class*="WB_text"]');
  }
}
```

### 第二步：注册

在 `main.js` 的 `PLATFORM_REGISTRY` 加一行：

```javascript
const PLATFORM_REGISTRY = [
  { host: "zhihu.com", adapter: ZhihuAdapter },
  { host: "weibo.com", adapter: WeiboAdapter },  // ← 新增
];
```

### PlatformAdapter 可覆盖的方法

| 方法 | 说明 | 默认行为 |
|------|------|----------|
| `extractComments()` | **必须** — 从页面提取评论元素 | 抛出错误 |
| `name()` | **必须** — 平台名称 | 抛出错误 |
| `getText(el)` | 从评论元素提取纯文本 | `el.textContent.trim().substring(0, 500)` |
| `onReveal(el)` | 点击已屏蔽评论后的额外行为 | 无 |
| `observerConfig()` | MutationObserver 配置 | 监听全部子节点 + style/class 属性 |
| `shouldRescan(mutations)` | 是否响应某次 DOM 变化 | 始终 true |
| `forceScan()` | 评论区按钮点击后的强力扫描 | null（不使用） |
| `isCommentClick(e)` | 判断点击是否与评论区展开相关 | false |
| `getClickRescanDelays()` | 评论区点击后的重扫延时序列 | [600, 1500, 3000] ms |

## 快捷键

| 快捷键 | 功能 |
|--------|------|
| `Alt+Shift+F` | 手动触发扫描 |
| `Alt+Shift+Z` | 清空记录重新扫描 |
| `Alt+Shift+X` | 导出所有评论到控制台（用于标注） |

## 注意事项

- 插件依赖本机运行的推理服务（`http://127.0.0.1:5000`），必须先启动 `server.py`
- 扩展重载后需刷新页面才能重新注入 content script
- 不支持无适配器的网站，指示灯会显示灰色"不支持"
