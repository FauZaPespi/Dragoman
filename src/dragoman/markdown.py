"""Split Markdown into pieces the model translates and pieces it must never see (code, blank lines)."""

import re

FENCE = re.compile(r"^(```|~~~)")
LINK_TARGET = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def segments(md: str):
    """Yield (translatable: bool, text). Fenced code blocks are returned untouched."""
    out, buf, code, fence = [], [], [], None
    for line in md.split("\n"):
        if fence:
            code.append(line)
            if line.strip().startswith(fence):
                out.append((False, "\n".join(code)))
                code, fence = [], None
            continue
        m = FENCE.match(line.strip())
        if m:
            if buf:
                out.append((True, "\n".join(buf)))
                buf = []
            fence, code = m.group(1), [line]
            continue
        buf.append(line)
    if code:
        out.append((False, "\n".join(code)))  # unclosed fence: keep as is
    if buf:
        out.append((True, "\n".join(buf)))
    return out


def chunks(text: str, limit: int):
    """Cut translatable text on blank lines, before headings when possible, max `limit` chars per chunk."""
    paras = re.split(r"(\n\s*\n)", text)
    out, cur = [], ""
    for p in paras:
        if cur and len(cur) + len(p) > limit and p.strip():
            out.append(cur)
            cur = ""
        cur += p
    if cur:
        out.append(cur)
    return out


def link_targets(md: str):
    return sorted(LINK_TARGET.findall(md))


def split_ws(s: str):
    """Leading whitespace, core, trailing whitespace: the model must not eat paragraph breaks."""
    core = s.strip()
    if not core:
        return s, "", ""
    i = s.index(core)
    return s[:i], core, s[i + len(core) :]
