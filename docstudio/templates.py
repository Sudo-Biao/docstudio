"""Built-in Markdown templates — the template library from the web app.

Each template mirrors the Document Studio web app. Use :func:`names` to list
them and :func:`get` to fetch the Markdown body.
"""
from __future__ import annotations

# slug -> {"title": zh title, "desc": zh description, "md": markdown body}
TEMPLATES = {
    "academic": {
        "title": "学术论文",
        "desc": "标题、摘要、引言、方法、实验、结论、参考文献结构",
        "md": "# 论文标题\n\n## 摘要\n\n本文提出……\n\n**关键词**：关键词1；关键词2\n\n## 1. 引言\n\n研究背景与动机。公式示例 $f(x)=\\sum_{i=1}^{n} w_i x_i$。\n\n## 2. 方法\n\n### 2.1 模型\n\n$$\\mathcal{L}=\\mathcal{L}_{cls}+\\lambda\\mathcal{L}_{reg}$$\n\n## 3. 实验\n\n| 方法 | 准确率 |\n|------|--------|\n| Baseline | 78.3% |\n| Ours | **85.1%** |\n\n## 4. 结论\n\n## 参考文献\n\n[1] Author. Title. Venue, Year.",
    },
    "techdoc": {
        "title": "技术文档",
        "desc": "概述、安装、用法、API、示例的标准技术文档",
        "md": "# 项目名称\n\n> 一句话简介。\n\n## 概述\n\n## 安装\n\n```bash\nnpm install package-name\n```\n\n## 快速开始\n\n```js\nimport { run } from 'package-name';\nrun();\n```\n\n## API\n\n### `run(options)`\n\n| 参数 | 类型 | 说明 |\n|------|------|------|\n| options | object | 配置项 |\n\n## 许可证\n\nMIT",
    },
    "minutes": {
        "title": "会议纪要",
        "desc": "时间、参会人、议题、决议、待办事项",
        "md": "# 会议纪要\n\n- **时间**：2026-06-20 14:00\n- **参会人**：\n- **主持**：\n\n## 议题\n\n1. \n2. \n\n## 讨论与决议\n\n## 待办事项\n\n- [ ] 事项一 — 负责人 — 截止日期\n- [ ] 事项二",
    },
    "readme": {
        "title": "README",
        "desc": "开源项目 README 模板，含徽章、特性、贡献",
        "md": "# 项目名\n\n简短描述。\n\n## ✨ 特性\n\n- 特性一\n- 特性二\n\n## 📦 安装\n\n```bash\n# ...\n```\n\n## 🚀 使用\n\n## 🤝 贡献\n\n欢迎 PR。\n\n## 📄 License\n\nMIT © 2026",
    },
    "weekly": {
        "title": "周报",
        "desc": "本周完成、下周计划、问题与风险",
        "md": "# 本周工作周报\n\n## ✅ 本周完成\n\n1. \n2. \n\n## 📋 下周计划\n\n1. \n\n## ⚠️ 问题与风险\n\n## 💡 备注",
    },
    "blog": {
        "title": "博客文章",
        "desc": "带封面、引言、小标题的文章结构",
        "md": "# 文章标题\n\n*发布于 2026-06-20*\n\n> 引言：用一段话抓住读者。\n\n## 背景\n\n## 正文小标题\n\n正文内容……\n\n## 结语\n\n感谢阅读。",
    },
}


def names():
    """Return the list of template slugs (academic, techdoc, minutes, ...)."""
    return list(TEMPLATES)


def info():
    """Return ``{slug: (title, description)}`` for all templates."""
    return {k: (v["title"], v["desc"]) for k, v in TEMPLATES.items()}


def get(name: str) -> str:
    """Return the Markdown body of template ``name`` (by slug or zh title)."""
    if name in TEMPLATES:
        return TEMPLATES[name]["md"]
    for v in TEMPLATES.values():
        if v["title"] == name:
            return v["md"]
    raise KeyError("unknown template %r; choose from: %s"
                   % (name, ", ".join(TEMPLATES)))
