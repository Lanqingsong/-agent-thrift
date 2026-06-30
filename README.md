# agent-thrift

> 让 AI 编程助手「省着花」——把多步文件操作合并成单次脚本调用，砍掉 50–90% 的 API 调用与 token 消耗，且**不牺牲 AI 的判断力**。

[English](./README.en.md) ｜ 中文

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
![Python](https://img.shields.io/badge/Python-3.x-blue.svg)
![Languages](https://img.shields.io/badge/langs-C%2FC%2B%2B%20｜Py%20｜JS%2FTS%20｜Java%20｜Go-orange.svg)

---

## 这是什么

`agent-thrift` 是一个给 **AI 编程助手** 用的技能（Skill）。

当你让 AI 帮忙改代码时，它常常反复「读文件 → 改一处 → 再读 → 再改 → 复核」，每一步都是
一次 API 调用，又慢又费 token。本技能把这些零碎动作**合并成单次 Python 脚本调用**，并要求
AI 用「零废话」的方式输出，从而把 API 调用量降低约 **50–90%**。

支持多语言：**C / C++ / Python / JavaScript / TypeScript / Java / Go**，
并附带一小组 **VS2010 / VC++ 2010** 老编译器的共性坑（编码、static 等）。

## 支持哪些 AI 工具

任何「**能读本地文件 + 能执行命令行脚本**」的 AI 编程助手都能用，包括但不限于：

- **Claude**（Claude Cowork / Claude Code）
- **Codex**（OpenAI Codex / Codex CLI）
- **workbuddy**
- 以及其它支持本地文件读写与 shell 的 agent

技能本身是「一份 SKILL.md 规则 + 一组 Python 脚本」，不绑定任何具体厂商。

## 安装

**最简单：把仓库地址发给你的 AI，让它自己安装。**

对 Claude / Codex / workbuddy 等，直接说一句：

> 帮我从 https://github.com/Lanqingsong/-agent-thrift 安装这个 skill

它会自行 clone 并放进技能目录。

或者手动 clone（指定目标目录名，避免仓库名首字符为短横线带来的麻烦）：

```bash
git clone https://github.com/Lanqingsong/-agent-thrift.git agent-thrift
```

只用 Python 标准库，**无需安装任何第三方依赖**。

## 它能帮你做什么

| 能力 | 一句话说明 |
|------|-----------|
| 批量编辑 | 一次调用完成「备份 + 多处替换 + 写回」，不再来回读写 |
| 工程体检 | 一键扫出调试刷屏（print/console.log/cout…）和非 ASCII 字符 |
| 编译诊断 | 跑构建、解析报错、给修复建议，支持 6 种编译器错误格式 |
| 改动对比 | 和备份快照对比，给出每个文件 `+增加/-删除` 行数摘要 |
| 安全读写 | 自动识别编码（UTF-8 / GBK / GB2312…），避免乱码 |
| 自动备份 | 任何破坏性修改前先存 `.bak-日期` 快照 |

## 原理：为什么能省，又不会让 AI「降智」

**省在哪里**

- AI 改代码的真正开销是**工具调用往返**：每改一处，都要把文件内容、工具结果重新塞回上下文，
  再让模型重新输出一遍推理。N 次小改 ≈ N 次完整往返，每次都重复吞掉一遍上下文。
- 本技能把多步合并成 1 次脚本调用（`batch-edit` 一次完成 *备份 + 读 + 改 + 写*），
  把 N 次往返压成 1 次。
- **「改完不复读」**规则：编辑结果脚本已确认，省掉每次动辄几百行的验证性重读。
- `scan` / `diagnose` / `diff_bak` 把「grep 五次 + 读三次」这类操作压成**一份结构化摘要**，
  模型只吞摘要、不吞一堆原始文件。
- **「零废话」输出**：模型用表格和数字直接给结果，不写叙述性长文，输出 token 同步下降。

**为什么不降智**

- 它**从不隐藏或截断 AI 真正需要看的代码**——需要看文件时照样完整读。砍掉的只是
  *重复的重读* 和 *废话叙述*，而不是有效信息。
- 合并由**确定性脚本**完成（Python 干文件搬运的脏活累活），模型的推理仍然基于**完整、准确**
  的内容，只是把机械的文件操作外包出去，判断权仍在模型手里。
- 精简输出只约束「怎么汇报」，不约束「怎么思考」，模型照常完整推理。
- 编码自动识别避免乱码、串行，反而让模型看到的内容**更准确**。
- 上下文更干净、噪声更少，还能缓解长上下文中的「中间遗忘」效应——对质量是**中性偏正向**。

**用到的技术**

- 调用合并 / 批处理（N 次工具调用 → 1 次脚本调用）
- 确定性脚本处理机械 I/O（纯 Python 标准库）
- 结构化摘要替代原始转储（scan / diagnose / diff）
- 输出风格约束（零废话、数据优先、量化）
- 编码自动检测（UTF-8 / GBK / GB2312 …）保证读写安全
- 快照备份 + 差异摘要（`.bak-日期` + `difflib`）
- 默认安全：破坏性修改前自动备份

## 中文编码与 PowerShell 稳健性

针对中文场景常见的「读不出/写乱码」做了加固：

- **自动识别** UTF-8 / UTF-8-BOM / UTF-16 / GBK / GB2312 / Big5，多数中文文件直接可用。
- **PowerShell 坑**：Windows PowerShell 5.1 的 `>` / `Out-File` 默认输出 **UTF-16LE+BOM**，
  用它抓的构建日志在 UTF-8 解析器看来全是乱码。`diagnose.py --log` 已能自动识别 UTF-16；
  若仍异常，改用 `cmd /c "build ... > build.log"` 或 `... | Out-File -Encoding utf8`。
- **程序优先、用户最后**（不增加你的负担）：绝大多数情况由脚本自动搞定——自动识别编码、
  写入时编码不兼容自动回退 UTF-8。识别只是「不确定」时（latin-1 兜底），对 ASCII 部分的
  改动仍是逐字节安全的，照常继续。**只有在「继续就会改坏文件」且自己重试 1–2 次仍无解的
  极少数情况**，AI 才会停下来，用一两句话请你确认（如文件编码、或把日志改存 UTF-8）。
  能自动解决的绝不打扰你。

## 快速上手

把代码文件夹连接给 AI 后，正常用自然语言让它改代码，AI 会在后台自动调用脚本。
你也可以在终端里直接运行：

```bash
# 改动前先备份
python scripts/backup.py 文件1.py 文件2.cpp

# 一次完成多处替换（自动备份）
python scripts/file_io.py batch-edit app.py '[["旧文本","新文本"]]'

# 工程体检（多语言）
python scripts/scan.py                 # 调试刷屏 + 非 ASCII
python scripts/scan.py --spam          # 只看调试日志刷屏

# 和备份对比，看改了多少
python scripts/diff_bak.py

# 构建并诊断报错（构建命令可自定义）
THRIFT_BUILD_CMD="go build ./..." python scripts/diagnose.py
python scripts/diagnose.py --log build.log   # 直接解析已有的构建日志
```

可选环境变量：

| 变量 | 作用 | 默认 |
|------|------|------|
| `THRIFT_PROJECT_ROOT` | 手动指定工程根目录 | 按脚本所在层级推断 |
| `THRIFT_BUILD_CMD` | 自定义构建命令（任意语言） | 找 `*.vcxproj` 用 MSBuild |

## 运行要求

- **Python 3**（仅标准库）。
- 编译诊断需要你项目自己的构建工具：C++ 用 MSBuild、Go 用 `go build`、TS 用 `tsc` 等
  （通过 `THRIFT_BUILD_CMD` 指定）。其余功能仅靠 Python 即可。

## 目录结构

```
agent-thrift/
├── SKILL.md          # 技能定义（AI 读取的规则与说明）
├── README.md         # 中文说明（本文件）
├── README.en.md      # 英文说明
├── LICENSE           # MIT
└── scripts/          # 命令行脚本（纯 Python 标准库）
    ├── _common.py    # 共享配置：扩展名 / 排除目录 / 编码检测
    ├── backup.py     # 批量备份
    ├── file_io.py    # 读 / 搜 / 批量编辑 / 写
    ├── scan.py       # 工程体检
    ├── diff_bak.py   # 备份对比
    └── diagnose.py   # 构建 + 错误解析
```

## 作者与许可证

**lanQS** ｜ 874953727@qq.com

本项目以 [MIT 许可证](./LICENSE) 开源，欢迎反馈问题与建议。
