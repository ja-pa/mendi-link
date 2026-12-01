"""Check documentation conventions during local, CI, and release builds."""

import ast
import os
import re
from pathlib import Path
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
            lang_token = language.split()[0] if language else ""
            if lang_token == "python":
                try:
                    compile(dedent("\n".join(code)), source, "exec")
                except SyntaxError as error:
                    raise PluginError(f"{source}:{start}: {error.msg} in Python example") from error
            fence = None
        else:
            code.append(line)
    if fence is not None:
        raise PluginError(f"{source}:{start}: unclosed code block")

    return re.sub(
        r"(?<=\]\()source://([^)]+)(?=\))",
        lambda match: source_url(match[1], config, source),
        markdown,
    )


def source_url(target, config, page_source):
    """Resolve a repository path and optional dotted Python definition."""
    relative_path, _, symbol = target.partition("#")
    root = Path(config.config_file_path).resolve().parent
    path = (root / relative_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise PluginError(f"{page_source}: source file not found: {relative_path}")

    ref = "main"
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        ref = os.environ["GITHUB_REF_NAME"]
    url = f"{config.repo_url.rstrip('/')}/blob/{ref}/{path.relative_to(root).as_posix()}"
    if not symbol:
        return url

    node = ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
    for name in symbol.split("."):
        node = next(
            (item for item in node.body
             if isinstance(item, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
             and item.name == name),
            None,
        )
        if node is None:
            raise PluginError(f"{page_source}: {symbol} is not defined in {relative_path}")
    return f"{url}#L{node.lineno}"
