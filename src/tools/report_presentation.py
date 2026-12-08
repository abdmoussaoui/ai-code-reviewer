"""Presentation helpers for the deliberately fenced synthesis in review reports."""
import re


def split_report_synthesis(report):
    """Return report prefix, mode, synthesis and suffix without changing stored Markdown."""
    marker = '## 6. AI-Generated Synthesis'
    if marker not in report:
        return report, None, '', ''
    prefix, rest = report.split(marker, 1)
    match = re.search(r'(?m)^Mode:\s*(LOCAL_ONLY|HYBRID|FALLBACK)\s*$', rest)
    if not match:
        return report, None, '', ''
    mode = match.group(1)
    tail = rest[match.end():]
    if mode == 'HYBRID':
        # Only unwrap the outer literal_block fence, not fences inside the LLM text.
        fence = re.search(r'(?m)^(`{3,})text\s*$', tail)
        if fence:
            close = re.search(r'(?m)^' + re.escape(fence.group(1)) + r'\s*$', tail[fence.end():])
            if close:
                start = fence.end()
                return prefix, mode, tail[start:start + close.start()].strip('\n'), tail[start + close.end():]
    next_section = re.search(r'(?m)^## [789]\. ', tail)
    return prefix, mode, (tail[:next_section.start()] if next_section else tail).strip(), (tail[next_section.start():] if next_section else '')


def safe_display_markdown(text):
    """Disable remote Markdown images while retaining literal code and normal links."""
    from markdown_it import MarkdownIt

    lines = text.splitlines(keepends=True)
    protected = set()
    for token in MarkdownIt('commonmark').parse(text):
        if token.type in ('fence', 'code_block') and token.map:
            protected.update(range(*token.map))
    for index, line in enumerate(lines):
        if index in protected:
            continue
        # Preserve inline-code spans; an image marker elsewhere is displayed as text.
        chunks = re.split(r'(`+[^`]*`+)', line)
        for position in range(0, len(chunks), 2):
            chunks[position] = re.sub(r'(?<!\\)!\[', r'\\![', chunks[position])
        lines[index] = ''.join(chunks)
    return ''.join(lines)
