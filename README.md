# bazi-analysis (八字排盘与分析 Skill)

一个开箱即用的 Agent Skill，结合**零外部依赖的 Python 3 天文节气排盘引擎**与**传统子平命理分析框架**，解决大模型直接排盘容易算错立春交节、月柱、十神与大运起运时间的问题。

## 目录结构

```text
bazi-analysis/
├── SKILL.md                         # Agent Skill 主指令文件
├── scripts/
│   └── bazi_chart.py                # 零依赖 Python 3 八字排盘脚本（支持 Markdown / JSON）
├── references/
│   └── analysis_framework.md        # 日主强弱、喜用神、干支作用与十神现代映射指南
└── README.md
```

## 核心特性

- **高精度天文节气计算**：内置 Jean Meeus 太阳视黄经算法，自动精确判定立春换年柱、十二节换月柱与大运交节起运岁数。
- **真太阳时换算**：传入出生地经度（`--longitude`）即可结合经度时差与均时差（Equation of Time）自动校正出生时刻。
- **完整命盘要素**：四柱干支、十神、地支藏干（本气/中气/余气）、十二长生、六十甲子纳音、年日空亡、常用神煞、五行明面与加权统计、大运排布与近期流年。
- **早晚子时可选**：默认采用主流 23:00 换日规则，支持通过 `--late-zi-same-day` 切换为“晚子时日柱不变、时柱按次日推算”。
- **零第三方依赖**：仅使用 Python 3 标准库，clone 或安装后即可直接运行。

## 快速使用

### 1. 作为 Agent Skill 使用

将整个 `bazi-analysis/` 目录放入你的 Agent Skills 目录（例如 Claude Code、Cursor、Gemini Skills 等支持 `SKILL.md` 规范的客户端），直接用自然语言提问即可触发，例如：

- “帮我排一下 1995 年 8 月 15 日下午 2 点半出生的男命八字，出生地郑州，分析一下性格和近两年流年。”
- “给我看看 2001-03-10 08:20 女命的四柱和大运。”

### 2. 命令行直接排盘

```bash
# 基础排盘（Markdown 输出）
python3 scripts/bazi_chart.py --date 1995-08-15 --time 14:30 --gender male

# 启用真太阳时（以郑州东经 113.625° 为例）并输出 JSON
python3 scripts/bazi_chart.py \
  --date 1995-08-15 \
  --time 14:30 \
  --gender male \
  --longitude 113.625 \
  --tz 8 \
  --format json
```

### 命令行参数说明

| 参数 | 必填 | 默认值 | 说明 |
| :--- | :---: | :---: | :--- |
| `--date` | 是 | - | 公历出生日期，格式 `YYYY-MM-DD` |
| `--time` | 是 | - | 24 小时制出生时间，格式 `HH:MM` 或 `HH:MM:SS` |
| `--gender` | 是 | - | 性别：`male`/`female` 或 `男`/`女` |
| `--tz` | 否 | `8.0` | 时区偏移（小时），默认东八区 |
| `--longitude` | 否 | `None` | 出生地经度（东经为正），传入即启用真太阳时 |
| `--late-zi-same-day` | 否 | `False` | 启用早晚子时区分（23:00-23:59 不换日柱） |
| `--dayun-count` | 否 | `8` | 输出大运步数 |
| `--current-year` | 否 | 当前年份 | 流年预览的基准年份 |
| `--format` | 否 | `markdown` | 输出格式：`markdown` 或 `json` |

## 免责声明

本项目用于中国传统干支历法研究与文化视角下的自我觉察参考，不构成医疗、法律、投资或重大人生决策的专业建议。
