"""AI document assistant — LLM-powered operations on Markdown / plain text.

Mirrors the *AI Assistant* of the Document Studio web app: a fixed set of
one-shot actions (polish, translate, summarise, expand, ...) plus a free-form
``instruction``. Every action is a single chat completion against whatever
OpenAI-compatible endpoint the :class:`~docstudio.llm.LLM` is configured for.
"""
from __future__ import annotations

import re
from typing import Optional

# action key -> system prompt (kept in sync with the web app's AI_ACTS)
ACTIONS = {
    "polish":    "你是中文技术写作助手。润色下面的 Markdown：提升流畅度、准确性与可读性，"
                 "规范标点与格式，严格保留原意与全部信息，不新增不删减。只输出 Markdown，不要解释。",
    "to_en":     "Translate the following Markdown into fluent, natural English. Preserve all "
                 "Markdown structure (headings, lists, tables, math $...$, code). Output only the "
                 "translated Markdown.",
    "to_zh":     "把下面的 Markdown 翻译成自然流畅的简体中文，保留所有 Markdown 结构"
                 "（标题、列表、表格、公式 $...$、代码）。只输出翻译后的 Markdown。",
    "summary":   "为下面的内容写一段简洁、准确的摘要（约150-250字）。只输出摘要的 Markdown 段落，不要解释。",
    "expand":    "扩展并丰富下面的内容：补充细节、例子与解释，保持原结构与风格，不偏离主题、不编造事实。"
                 "只输出 Markdown。",
    "condense":  "精炼下面的内容：去除冗余，保留要点与关键信息，保持 Markdown 结构。只输出 Markdown。",
    "continue":  "延续下面文档的主题、风格与结构，自然地继续往下写 1-3 段。只输出新增的 Markdown 内容，"
                 "不要重复已有内容。",
    "grammar":   "修正下面文档中的语法、拼写与标点错误，不改变原意与写作风格。只输出修正后的 Markdown。",
    "formal":    "把下面的内容改写为更正式、专业的书面语，保留全部信息与 Markdown 结构。只输出 Markdown。",
    "titles":    "为下面的文档给出 5 个高质量的标题建议，用 Markdown 无序列表呈现。只输出列表。",
    "outline":   "根据下面的内容或主题，生成一个结构化的 Markdown 多级标题大纲。只输出大纲。",
    "fix_latex": "修正下面 LaTeX / Markdown 数学公式中的语法错误（缺失的 $、未配对的花括号、"
                 "拼错的命令等），不改变实际内容与结构。只输出修正后的内容。",
}

_CUSTOM_SYS = ("你是专业文档编辑助手。严格按用户指令处理下面的 Markdown 文档/文本。"
               "只输出处理后的 Markdown 结果，不要解释、不要整篇代码围栏。")


def list_actions():
    """Return the available action keys."""
    return list(ACTIONS)


def _strip_fence(s: str) -> str:
    s = re.sub(r"^\s*```(?:markdown|md)?\s*\n?", "", s, flags=re.I)
    s = re.sub(r"\n?```\s*$", "", s)
    return s.strip()


def assist(llm, text: str, action: Optional[str] = None,
           instruction: Optional[str] = None) -> str:
    """Run an AI assistant operation on ``text`` and return the result.

    Provide ``action`` (one of :data:`ACTIONS`) and/or a free-form
    ``instruction``. With both, the instruction refines the chosen action.
    """
    if llm is None:
        raise RuntimeError("assist() needs an LLM — create DocumentStudio(llm=LLM(...)).")
    text = text or ""
    if action:
        if action not in ACTIONS:
            raise ValueError("unknown action %r; choose from: %s"
                             % (action, ", ".join(ACTIONS)))
        system = ACTIONS[action]
        user = (("指令：%s\n\n" % instruction) if instruction else "") + \
               (("文档：\n" + text) if text.strip() else "（文档为空）")
    else:
        if not instruction:
            raise ValueError("provide either action= or instruction=")
        system = _CUSTOM_SYS
        user = "指令：%s\n\n文档：\n%s" % (instruction, text)
    return _strip_fence(llm.chat(system, user))
