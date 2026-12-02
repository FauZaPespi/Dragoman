"""Split Markdown into pieces the model translates and pieces it must never see (code, blank lines)."""

import re

FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
LINK_TARGET = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
# Everything the model must copy unchanged: inline link/image targets, <autolinks>, reference definitions,
# HTML href/src values, inline code spans and interface placeholders ({name}, {{name}}, ${name}, %s, %1$d).
# printf tokens need the conversion letter right after the % (or its flags) and no letter after it, so
# "50 % des" and "30%de" are prose, not placeholders.
INVARIANTS = [
    LINK_TARGET,
    re.compile(r"<((?:https?|mailto):[^>\s]+)>"),
    re.compile(r"^ {0,3}\[[^\]]+\]:\s*(\S+)", re.M),
    re.compile(r"""(?:href|src)\s*=\s*["']([^"']+)["']"""),
    re.compile(r"(`+)([^`]|[^`].*?[^`])\1"),
    PLACEHOLDER := re.compile(
        r"(\{\{\s*[A-Za-z_][\w.]*\s*\}\}"  # {{name}} (Handlebars, Vue, Jinja)
        r"|\$\{[^{}\s]+\}"  # ${name} (JS template, shell)
        r"|\{[A-Za-z_]\w*\}|\{\d+\}"  # {name}, {0} (Python, ICU, i18next with custom braces)
        r"|%(?:\d+\$)?(?:\([A-Za-z_]\w*\))?[-+#0]?\d*(?:\.\d+)?[sdifuxXeEgGcp@](?![\w'’]))"  # printf: %s %d %1$s %(n)s %.2f %@
    ),
]
LIST_ITEM = re.compile(r"^ {0,3}(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")
SENTENCE_END = re.compile(r"(?<=[.!?…。！？])\s+")


def _indented_code(lines):
    """Split prose lines into (translatable, text) around CommonMark indented code blocks: 4 spaces or a tab, after
    a blank line, not inside a list (there indentation continues the item)."""
    out, buf, code, in_list, prev_blank = [], [], [], False, True
    for line in lines:
        blank = not line.strip()
        indented = line.startswith(("    ", "\t")) and not blank
        if code:
            if blank or indented:
                code.append(line)
                continue
            # Blank lines at the end of the block go back to the prose.
            tail = []
            while not code[-1].strip():
                tail.insert(0, code.pop())
            out.append((False, "\n".join(code)))
            code, buf = [], tail
        if indented and prev_blank and not in_list:
            if buf:
                out.append((True, "\n".join(buf)))
                buf = []
            code = [line]
            continue
        if LIST_ITEM.match(line):
            in_list = True
        elif not blank and not line.startswith(("  ", "\t")):
            in_list = False
        buf.append(line)
        prev_blank = blank
    if code:
        tail = []
        while not code[-1].strip():
            tail.insert(0, code.pop())
        out.append((False, "\n".join(code)))
        buf = tail
    if buf:
        out.append((True, "\n".join(buf)))
    return out


def segments(md: str):
    """Yield (translatable: bool, text). Fenced and indented code blocks are returned untouched."""
    out, buf, code, fence = [], [], [], None
    for line in md.split("\n"):
        if fence:
            code.append(line)
            m = FENCE.match(line)
            # CommonMark: same character, at least as long, nothing after it.
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not m.group(2).strip():
                out.append((False, "\n".join(code)))
                code, fence = [], None
            continue
        m = FENCE.match(line)
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            if buf:
                out.extend(_indented_code(buf))
                buf = []
            fence, code = m.group(1), [line]
            continue
        buf.append(line)
    if code:
        out.append((False, "\n".join(code)))  # unclosed fence: keep as is
    if buf:
        out.extend(_indented_code(buf))
    return out


def _pack(pieces, limit):
    out, cur = [], ""
    for p in pieces:
        if cur and len(cur) + len(p) > limit and p.strip():
            out.append(cur)
            cur = ""
        cur += p
    if cur:
        out.append(cur)
    return out


def _split_keep(pattern, text):
    """Split after each separator, keeping it on the left piece, so "".join() gives the text back."""
    pieces, last = [], 0
    for m in pattern.finditer(text):
        pieces.append(text[last : m.end()])
        last = m.end()
    pieces.append(text[last:])
    return [p for p in pieces if p]


def chunks(text: str, limit: int):
    """Cut text into pieces of at most `limit` characters, preferring blank lines, then line breaks, then sentence
    ends. A single sentence longer than the limit stays whole. "".join(chunks(t)) == t."""
    out = []
    for piece in _pack(re.split(r"(\n\s*\n)", text), limit):
        if len(piece) <= limit:
            out.append(piece)
            continue
        for line in _pack(_split_keep(re.compile(r"\n"), piece), limit):
            out.extend([line] if len(line) <= limit else _pack(_split_keep(SENTENCE_END, line), limit))
    return out


def link_targets(md: str):
    """Link and image URLs, autolinks, reference definitions, HTML href/src, inline code and placeholders, sorted."""
    found = []
    for rx in INVARIANTS:
        for m in rx.finditer(md):
            found.append(m.group(0) if rx.groups > 1 else m.group(1))
    return sorted(found)


def split_ws(s: str):
    """Leading whitespace, core, trailing whitespace: the model must not eat paragraph breaks."""
    core = s.strip()
    if not core:
        return s, "", ""
    i = s.index(core)
    return s[:i], core, s[i + len(core) :]
