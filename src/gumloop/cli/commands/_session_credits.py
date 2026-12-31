from __future__ import annotations

from collections.abc import Iterator
from typing import NamedTuple

from gumloop.cli.commands._table import format_number
from gumloop.cli.commands._table import print_line
from gumloop.types import SessionCreditBreakdown
from gumloop.types import SessionUsage

_KIND_LABELS = {
    "chat": "Chat and reasoning",
    "tool": "Tool calls",
    "brain": "Brain",
    "flow": "Workflows",
    "compute": "Compute",
    "platform": "Platform",
    "evaluation": "Evaluations",
    "voice": "Voice",
    "other": "Other",
}


class _Line(NamedTuple):
    label: str
    credits: float
    note: str = ""


def _describe_tools(breakdown: SessionCreditBreakdown, total: float) -> str:
    parts = [f"{tool.name} {format_number(tool.credits)}" for tool in breakdown.tools]
    unnamed = total - sum(tool.credits for tool in breakdown.tools)
    if parts and unnamed >= 0.01:
        parts.append(f"other {format_number(unnamed)}")
    return f"({', '.join(parts)})" if parts else ""


def _name_subagent(subagent: SessionCreditBreakdown) -> str:
    if subagent.session_id is None:
        return "Hidden from you"
    return subagent.name or subagent.agent_id or subagent.session_id


def _list_subagents(subagents: list[SessionCreditBreakdown], indent: str) -> Iterator[_Line]:
    for subagent in subagents:
        yield _Line(f"{indent}{_name_subagent(subagent)}", subagent.credits)
        yield from _list_subagents(subagent.subagents, f"{indent}  ")


def _list_lines(breakdown: SessionCreditBreakdown) -> Iterator[_Line]:
    known = [kind for kind in _KIND_LABELS if kind in breakdown.by_kind]
    for kind in (*known, *sorted(breakdown.by_kind.keys() - _KIND_LABELS.keys())):
        cost = breakdown.by_kind[kind]
        yield _Line(
            f"  {_KIND_LABELS.get(kind, kind.capitalize())}",
            cost,
            _describe_tools(breakdown, cost) if kind == "tool" else "",
        )
    if breakdown.subagents:
        yield _Line("  Subagents", sum(subagent.credits for subagent in breakdown.subagents))
        yield from _list_subagents(breakdown.subagents, "    ")
    if breakdown.waived_credits:
        yield _Line("  Waived", breakdown.waived_credits, "(not charged)")


def print_session_credits(usage: SessionUsage | None) -> None:
    if usage is None or usage.credit_cost is None:
        return
    print_line(f"\nCredits: {format_number(usage.credit_cost)}")
    lines = list(_list_lines(usage.breakdown)) if usage.breakdown else []
    label_width = max((len(line.label) for line in lines), default=0)
    credit_width = max((len(format_number(line.credits)) for line in lines), default=0)
    for line in lines:
        credits = format_number(line.credits).rjust(credit_width)
        print_line(f"{line.label.ljust(label_width)}   {credits}   {line.note}".rstrip())
