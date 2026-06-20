"""Render a RecipeRecord as RecipeMD-flavored Markdown."""
from markdownify import markdownify


def _frontmatter(record):
    lines = ["---", f"source: {record.source}"]
    if record.date is not None:
        lines.append(f"date: {record.date}")
    lines.append("---")
    return "\n".join(lines)


def to_markdown(record):
    parts = [_frontmatter(record), "", f"# {record.title}", ""]
    if record.categories:
        parts.append("*" + ", ".join(record.categories) + "*")
        parts.append("")
    body = markdownify(record.content_html, heading_style="ATX",
                       strip=["script", "style"]).strip()
    parts.append(body)
    return "\n".join(parts).rstrip() + "\n"
