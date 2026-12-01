# Stock Event — 港美股交易日历 Chrome 插件

轻量级港美股交易辅助插件，采用 **GitHub Actions + 独立 `data` 分支** 零成本托管全市场数据。

## 功能特性
- **24 小时本地时区进度条**：动态换算港股（早盘/午盘）与美股（盘前/盘中/盘后），自动处理美国夏/冬令时。
- **美股全市场事件**：每日定时抓取未来 14 天全美股分红（除权日）与拆股/合股数据。
- **自选股置顶**：在插件内设置自选股，自动在全市场列表中置顶高亮，通过 `chrome.storage.sync` 跨设备同步。
- **休市与半日市提醒**：内置港美股年度节假日与半日市配置，实时联动浏览器图标角标（`US` / `HK`）。

## 快速部署步骤

### 1. 推送代码到 GitHub
```bash
git init
git add .
git commit -m "init: stock_event chrome extension and data pipeline"
git branch -M main
git remote add origin https://github.com/yszr149/stock_event.git
git push -u origin main
```

### 2. 触发首次数据抓取
1. 打开 `https://github.com/yszr149/stock_event/actions`
2. 点击左侧 **Update Market Data** → 右侧 **Run workflow**
3. 等待约 30 秒运行完成，仓库会自动生成 `data` 分支并包含 `data/market_data.json`（每次运行都会覆盖提交，保持仓库极小体积）。

### 3. 安装 Chrome 插件
1. 打开 Chrome 访问 `chrome://extensions/`
2. 开启右上角 **开发者模式**
3. 点击 **加载已解压的扩展程序**，选择本项目中的 `extension/` 目录即可使用。
