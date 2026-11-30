"""Check documentation conventions during local, CI, and release builds."""

import re
from textwrap import dedent

from mkdocs.exceptions import PluginError


def on_page_markdown(markdown, *, page, config, files):
    source = page.file.src_uri
    for key in ("title", "description"):
        value = page.meta.get(key)
        if not isinstance(value, str) or not value.strip():
            raise PluginError(f"{source}: missing or empty {key} in frontmatter")
    position = page.meta.get("sidebar_position")
    if type(position) is not int or position < 1:
        raise PluginError(f"{source}: sidebar_position must be a positive integer")

    fence = None
    for number, line in enumerate(markdown.splitlines(), start=1):
        match = re.fullmatch(r"\s*(`{3,}|~{3,})(.*)", line)
        if fence is None:
            if match:
                fence, language = match[1], match[2].strip()
                if not language:
                    raise PluginError(f"{source}:{number}: fenced code block needs a language")
                start = number
                code = []
        elif match and match[1].startswith(fence) and not match[2].strip():
            if language == "python":
                try:
                    compile(dedent("\n".join(code)), source, "exec")
                except SyntaxError as error:
                    raise PluginError(f"{source}:{start}: {error.msg} in Python example") from error
            fence = None
        else:
            code.append(line)
    if fence is not None:
        raise PluginError(f"{source}:{start}: unclosed code block")
