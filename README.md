# FlowPilot Hybrid Engine

> **魔搭 AI 公开赛 2027 · 课题 5.2《高速高精度桌面与浏览器混合执行引擎（Computer / Browser Use）》参赛开源项目**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-green.svg)](pyproject.toml)
[![Zero Core Deps](https://img.shields.io/badge/Core%20Dependencies-0-brightgreen.svg)](pyproject.toml)

**FlowPilot Hybrid Engine** 是一个**极低成本、DOM 优先 + 视觉兜底（DOM-First, Vision-Fallback）**的桌面与浏览器混合执行引擎。借鉴 `midscene`、`browser-use` 与 Playwright 生态理念，核心引擎采用**纯 Python 标准库零依赖**架构，默认在离线 Mock 模式下即可一键完成端到端回放与基准测试，并原生支持无缝接入 Playwright 真实浏览器与国产免费多模态大模型（魔搭 `Qwen2.5-VL`、智谱 `glm-4v-flash`、通义千问 VL）。

---

## 核心特性

1. **DOM + 视觉混合路由执行器（Hybrid Router）**
   - **Tier-1 结构化快路径**：优先基于 DOM / Accessibility Tree 语义打分（支持中英文双语分词、CSS Selector、`role`、`aria-label`、`placeholder`、`data-testid`），实现**亚毫秒级定位、零视觉 Token 消耗**。
   - **Tier-2 视觉自动降级**：当 DOM 定位置信度不足，或遇到 `Canvas` 画布、动态遮罩弹窗、无语义标签图标时，自动截图并降级调用 OpenAI-compatible 视觉模型返回精确坐标。
   - **零成本多模型预设**：内置魔搭 API-Inference（`Qwen/Qwen2.5-VL-7B-Instruct`）、智谱（`glm-4v-flash`）、通义千问（`qwen-vl-plus`）预设与离线 `MockVisionClient`。

2. **高危操作安全护栏（Safety Guardrail）**
   - 在真正派发点击/输入/提交动作前，对**支付结算、删除注销、登录凭据、表单提交/发布**等高危动作进行规则拦截。
   - 输出结构化 `ConfirmationRequest` 人工确认钩子（HITL Hook），自动对密码/Token 字段执行 `***REDACTED***` 脱敏，并写入完整审计日志。

3. **端到端回放报告与开箱即用评测基准**
   - 自动产出机器可读的 `benchmark_report.json` 与独立可交互 `benchmark_report.html` 回放报告，包含每步耗时、路由通道（DOM / Vision / Blocked）、视觉 Token 节省率与安全拦截详情。
   - 内置 3 个可复现评测用例（电商检索加购与支付拦截、Canvas/动态弹窗视觉降级、账号中心混合路由与删除拦截）及完整自动化单元测试。

---

## 系统架构

```mermaid
flowchart LR
    A[ActionStep 任务步骤] --> B[Tier-1: DOMLocator\nDOM / Accessibility 语义定位]
    B -->|置信度 >= 0.65\n0 Vision Tokens| D{SafetyGuardrail\n高危操作安全护栏}
    B -->|失败 / Canvas / 动态弹窗| C[Tier-2: VisionClient\nGLM-4V-Flash / Qwen-VL / Mock]
    C -->|返回屏幕坐标| D
    D -->|高危且未批准| E[BLOCKED\n输出 ConfirmationRequest 钩子]
    D -->|低危或人工放行| F[PageAdapter 执行层\nPlaywright / DesktopBridge / Simulated]
    E --> G[ReportGenerator\nJSON + HTML 端到端回放报告]
    F --> G
```

---

## 一键运行与测试（零依赖、零 API Key）

```bash
# 1. 运行全部单元测试（10 个用例，纯标准库，无需 pip install）
python3 -m unittest discover -s tests -v

# 2. 运行 3 个开箱即用评测基准并生成 JSON + HTML 回放报告
python3 -m flowpilot benchmark --output-dir reports
```

运行完成后，直接在浏览器打开 `reports/benchmark_report.html` 即可查看可视化执行回放报告。

---

## 本地评测基准结果

基于内置 3 个典型混合场景（共 11 个执行步骤，对比纯视觉 Agent 每步 1,280 Tokens 基线）：

| 评测用例 | 场景说明 | 总步数 | DOM 直达 | 视觉降级 | 安全拦截 | 视觉 Token 消耗 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **BM-01** | 电商检索加购与高危支付拦截 | 4 | 3 | 0 | 1（立即支付） | 0 |
| **BM-02** | 复杂 Canvas 与动态弹窗自动降级视觉 | 3 | 1 | 2 | 0 | 2,560 |
| **BM-03** | 账号中心混合操作与永久删除拦截 | 4 | 2 | 1 | 1（永久删除账号） | 1,280 |
| **汇总** | **3 个端到端场景** | **11** | **6** | **3** | **2（100% 精准拦截）** | **3,840（节省 72.7%）** |

- **DOM 定位与零 Token 节省率**：相对纯 VLM 方案节省 **72.73%** 视觉 Token（节省 10,240 Tokens）。
- **端到端平均单步耗时**：离线基准 **~2.71 ms/步**（DOM 快路径亚毫秒级，仅在 Canvas/动态弹窗步骤触发视觉降级）。

---

## 接入真实浏览器与国产免费视觉模型

### 1. 接入国产免费多模态模型（OpenAI-Compatible）

```python
from flowpilot import HybridExecutionEngine, OpenAICompatibleVisionClient, SimulatedPageAdapter

# 支持 preset: "modelscope" (Qwen2.5-VL-7B) / "zhipu" (glm-4v-flash) / "qwen" (qwen-vl-plus)
vision = OpenAICompatibleVisionClient(provider="zhipu")  # 读取环境变量 ZHIPU_API_KEY
engine = HybridExecutionEngine(adapter=SimulatedPageAdapter(), vision_client=vision)
```

支持通过环境变量覆盖任意 OpenAI 兼容端点：
- `FLOWPILOT_VL_BASE_URL`
- `FLOWPILOT_VL_MODEL`
- `FLOWPILOT_VL_API_KEY`（或对应 `MODELSCOPE_API_KEY` / `ZHIPU_API_KEY` / `DASHSCOPE_API_KEY`）

### 2. 接入 Playwright 真实浏览器（可选）

```bash
pip install -e ".[browser]"
playwright install chromium
```

```python
from playwright.sync_api import sync_playwright
from flowpilot import ActionStep, ActionType, HybridExecutionEngine, PlaywrightPageAdapter

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://example.com")
    engine = HybridExecutionEngine(adapter=PlaywrightPageAdapter(page))
    result = engine.execute_step(ActionStep("s1", ActionType.CLICK, "More information"))
    print(result.to_dict())
    browser.close()
```

---

## 项目目录结构

```text
flowpilot-hybrid-engine/
├── flowpilot/
│   ├── models.py          # 核心数据结构（DOMNode / ActionStep / ExecutionReport）
│   ├── dom_locator.py     # Tier-1 DOM / Accessibility 语义定位器
│   ├── vision_client.py   # Tier-2 OpenAI 兼容视觉模型客户端 + MockVisionClient
│   ├── guardrail.py       # 高危操作安全护栏与人工确认钩子
│   ├── adapters.py        # PageAdapter / Playwright / DesktopBridge / Simulated 适配层
│   ├── engine.py          # HybridExecutionEngine 混合路由核心引擎
│   ├── reporter.py        # JSON + HTML 端到端回放报告生成器
│   └── cli.py             # 命令行入口（python3 -m flowpilot）
├── benchmarks/
│   ├── cases.py           # 3 个开箱即用可复现评测用例
│   └── run_benchmarks.py  # 基准评测执行脚本
├── tests/                 # 10 个自动化单元与集成测试
├── pyproject.toml
└── LICENSE                # MIT License
```

---

## License

本项目采用 [MIT License](LICENSE) 开源。
