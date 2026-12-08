"""The reading model's answer (a markdown table) → the grid tabular.py reads."""

import re
from typing import Any

from services.tabular import Context, ParsedTable, read_grid


def _cells(line: str) -> list[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _is_separator(cells: list[str]) -> bool:
    return all(cell and set(cell) <= set("-: ") for cell in cells)


def markdown_grid(markdown: str) -> list[list[Any]]:
    """Every table line as a list of cells; prose and separator lines are dropped."""
    grid: list[list[Any]] = []
    for line in markdown.splitlines():
        if "|" not in line:
            continue
        cells = _cells(line)
        if len(cells) >= 3 and not _is_separator(cells):
            grid.append(cells)
    return grid


def card_line(markdown: str) -> str:
    """The card the model says the statement is for, from its `Card:` line; empty when it
    didn't say or wrote `unknown`."""
    for line in markdown.splitlines():
        head, _, rest = line.strip().partition(":")
        if head.strip().lower() == "card" and "|" not in line:
            value = rest.strip().strip("`").strip()
            value = re.sub(r"\s+ending\s+(unknown|\?+|x+)$", "", value, flags=re.IGNORECASE)
            return "" if value.lower() in ("", "unknown") else value[:120]
    return ""


def parse_table(markdown: str, ctx: Context) -> ParsedTable:
    """Every purchase in the model's table."""
    return read_grid(markdown_grid(markdown), ctx)
