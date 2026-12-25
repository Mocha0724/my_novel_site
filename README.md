# 万卷书库 · 小说书目索引站

把各家小说网站公开的**书目信息**聚合到一起，按老式门户站的方式分类、排行、检索。
**只收录书目与原文外链，不存储任何小说正文，不存储封面图。**

- 站点根目录：`site/`（纯静态，零依赖，可直接丢到 GitHub Pages）
- 采集与构建：`crawler/`（Python 3.10+，只用标准库，无需 `pip install`）
- 自动化：`.github/workflows/deploy.yml`（定时采集 → 构建分片 → 部署 Pages）
- 线上地址：<https://mocha0724.github.io/my_novel_site/>（首次部署 2026-12-25，共 933 部 / 4 站 / 15 类）

---

## 一、部署到 GitHub Pages（三步）

1. 把本仓库推到 GitHub（默认分支 `main`）。
2. 仓库 **Settings → Pages → Build and deployment → Source** 选 **GitHub Actions**。
3. **Actions** 页签里等 `crawl-build-deploy` 跑完（首次约 10–15 分钟：4 个站点限速采集、约 300 个详情页），页面地址会出现在部署任务里：
   `https://<用户名>.github.io/my_novel_site/`

之后每次 push 到 `main`、或每周一 UTC 03:00（北京时间 11:00）都会自动重跑；也可以在 Actions 里手动
**Run workflow**，顺便填 `pages`（翻页数）和 `detail_limit`（详情页补全条数）临时加大采集量。

> 前端全部用**相对路径**（`./css/`、`./data/`、`./js/`），所以放在 `https://xxx.github.io/my_novel_site/`
> 这种子路径下也能正常工作，不需要改任何配置。

### 本地预览

```bash
python3 -m http.server 8137 -d site
# 打开 http://localhost:8137
```

（不能直接双击 `site/index.html`：浏览器会拦截 `file://` 下的 `fetch`。）

---

## 二、版权说明（重要，先读这一节）

| 内容 | 是否入库 | 说明 |
|---|---|---|
| 书名、作者、分类、字数、状态、更新时间、评分 | ✅ 入库 | 属于事实性信息，一般不受著作权保护 |
| 简介 | ⚠️ 仅存**节选 ≤ 80 字** | 整段简介属于受保护的表达，代码里 `build_data.py` 的 `SYN_MAX` 做了硬截断并自动加 `…` |
| 小说正文 / 章节 | ❌ 完全不抓 | 采集器只访问列表页与详情页，不请求任何章节接口 |
| 封面图 | ❌ 不存 | 页面上没有封面，也不拉取图片 |
| PDF / 离线文件 | ❌ 不生成 | — |

抓取侧还做了这些约束：遵守 `robots.txt`（`--no-robots` 默认关闭）、同域名请求间隔 ≥ 1 秒并带随机抖动、
失败退避重试、不绕验证码、不模拟登录。站内每个书目详情页都保留「去原站阅读」外链和来源站标注。

**关于「只给自己和家人用」**：GitHub Pages 对**公开仓库**免费、对**私有仓库**需要 GitHub Pro/Team。
两种做法任选：

- **公开仓库 + Pages**（零成本）：全站只有书名、作者和几十字节的简介节选，没有正文，风险很低；介意被搜到可以在页脚加 `robots` 禁止索引。
- **私有仓库 + Pro 的私有 Pages**：只有登录且有权限的人才看得到；或者私有仓库不发布，直接 `git pull` 后在本地 `python3 -m http.server` 跑给家人看（同一局域网用电脑 IP 访问）。

如果仍然想更保守：把 `crawler/build_data.py` 里 `SYN_MAX` 改成 `0`，简介就彻底不入库，只剩事实字段。

发现条目有误可提 Issue；如权利人要求删除某条，删掉对应 id 重新构建即可。

---

## 三、目录结构

```
crawler/
  http_client.py     零依赖 HTTP 客户端：限速、重试、gzip、编码探测、robots 检查
  taxonomy.py        统一分类 + 各站原分类映射 + 字数/日期/评分解析
  pinyin.py          汉字拼音首字母（GB2312 区间法，零依赖）
  normalize.py       原始记录 → 统一书目记录（含 AI 标注信号）
  ai_score.py        简介抽样打分（OpenAI 兼容接口，结果缓存）
  build_data.py      归一化去重 → 写前端分片 site/data/、主数据 data/books.jsonl
  pipeline.py        采集编排入口
  sites/
    __init__.py      适配器注册表（+ PENDING 待适配站点及原因）
    qimao.py         七猫中文网（书库列表，服务端渲染）
    qidian.py        起点中文网移动端（榜单 + 详情页 og:novel 元数据）
    ciweimao.py      刺猬猫（书库表格 + 详情页）
    sfacg.py         SF 轻小说（书库列表，含评分）
site/                前端（index.html / css / js / data）
data/                工作数据，不入库（由采集与构建生成）
```

## 四、采集与构建

```bash
# 抓 4 个站点，每个列表入口翻 2 页，每站补全 80 个详情页
python3 -m crawler.pipeline --sites qimao,qidian,ciweimao,sfacg --pages 2 --detail-limit 80 --delay 1.2

# 归一化 + 构建分片
python3 -m crawler.build_data
```

可选：配置模型给简介打 AI 概率分（不配则全部保持「未判定」）

```bash
export AI_SCORING_API_KEY=sk-...
export AI_SCORING_API_BASE=https://api.openai.com/v1   # 任意 OpenAI 兼容接口
export AI_SCORING_MODEL=gpt-4o-mini
python3 -m crawler.ai_score --limit 300
python3 -m crawler.build_data
```

在 Actions 里则配置同名 Secrets / Variables：`AI_SCORING_API_KEY`（Secret）、`AI_SCORING_API_BASE`、`AI_SCORING_MODEL`（Variables）。

### 当前站点适配状态

| 站点 | 状态 | 入口 |
|---|---|---|
| 七猫中文网 | ✅ 已适配 | `https://www.qimao.com/shuku/a-a-a-a-a-a-a-click-{page}/` + 分类页 |
| 起点中文网 | ✅ 已适配（移动端） | `https://m.qidian.com/rank/{月票/畅销/阅读/推荐/更新/签约/新书/书友}/` |
| 刺猬猫 | ✅ 已适配 | `https://www.ciweimao.com/book_list/0-0-{排序}-0-0-0/quanbu/{page}` |
| SF 轻小说 | ✅ 已适配 | `https://book.sfacg.com/List/default.aspx?PageIndex={page}` + `tid=` 分类 |
| 番茄小说 | ⏳ 未适配 | 列表页有字体混淆（字形映射），书名会被替换成错误汉字 |
| 晋江文学城 | ⏳ 未适配 | 作品库页依赖 JS 渲染，需找静态入口 |
| 纵横 / 17K / 飞卢 | ⏳ 未适配 | 列表走接口或入口已调整 |

### 加一个新站点

1. 在 `crawler/sites/` 新建 `xxx.py`，实现：
   `KEY`、`NAME`、`HOME`、`targets(client, max_pages)`、`parse_list(html, url)`、`detail_url(raw)`、`parse_detail(html, raw)`。
2. 在 `crawler/sites/__init__.py` 的 `REGISTRY` 里登记。
3. 在 `crawler/taxonomy.py` 的 `SITE_RULES` 加该站分类映射。
4. 跑一遍 `python3 -m crawler.pipeline --sites xxx --pages 1 --detail-limit 0` 看字段是否齐全。

---

## 五、数据口径

- **分类**：18 个预置统一分类（当前命中 14 个：玄幻/仙侠/都市/历史/科幻/古代言情/…），由各站原始分类映射，详情页保留原站分类。
- **AI 判定**四级：
  - `AI 标注`（来源方明确标注：平台标签 / 作者自述 / 页面文本含「AI 生成、AIGC」等）
  - `疑似 AI`（模型对书名+简介抽样打分 ≥ 0.75，间接证据）
  - `判非 AI`（模型打分 ≤ 0.25，只说明简介不像 AI 文案）
  - `未判定`（来源未标注且未打分）
- **评分**：只有原站提供时才存在（目前仅 SF 轻小说）。
- **更新时间**：原站标注的日期；缺失则为空，按年份筛选时不参与。

## 六、前端：两套皮肤 + 复古动线

站点提供两套皮肤，导航栏右上角按钮一键切换（`localStorage.wjsk_theme` 记住选择），也可用地址参数强制：
`index.html?theme=classic` / `index.html?theme=modern`。

| 皮肤 | 观感 |
|---|---|
| 古早门户风（默认 `classic`） | 藏蓝渐变头图、米白纸底、宋体标题、三栏门户、表格列表 |
| 明快现代风（`modern`） | 白底浅蓝、圆角卡片、无衬线标题、蓝色主按钮 |

两套皮肤**共用同一套 DOM 与动线**，只换 CSS 变量（`site/css/style.css` 顶部两块 `:root` / `html[data-theme="modern"]`）：

```
首页（分类宫格 + 最新更新）
  └─ 左栏「作品分类」/「来源站点」 ──▶ 分类列表页
                                        ├─ 筛选条：频道 / 状态 / 来源 / 字数 / 更新年份 / AI 标注 / 排序
                                        ├─ 表格：作品名(+简介节选) / 分类 / 作者 / 来源 / 字数 / 更新 / 状态
                                        └─ 点击书名 ──▶ 详情页
                                                          ├─ 元数据表（书名、作者、原站分类、本站分类、字数、状态、更新时间…）
                                                          ├─ 内容简介（≤80字节选）
                                                          ├─ AI 判定与依据
                                                          └─ 「去原站阅读」──▶ 来源站官网
```

## 七、前端路由

- `#/` 首页
- `#/c/{分类key}` 分类列表；`#/c/all` 全部作品（`?ch=男生&site=qimao&st=完结&w=100-200&yr=2026&ai=suspected&sort=words&page=2`）
- `#/search?q=关键词`（书名 / 作者 / 拼音首字母）
- `#/book/{id}` 详情页（id 形如 `qidian:1010868264`）
- `#/rank` 排行榜 · `#/about` 收录与 AI 口径说明
