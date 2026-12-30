from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

RESOURCES = Path(__file__).resolve().parent.parent / "src" / "gumloop" / "resources"
DOCS_INDEX = "https://docs.gumloop.com/llms.txt"
API_PREFIX = "/api/v1"
TOPICS = frozenset(
    {
        "agents",
        "sessions",
        "skills",
        "triggers",
        "folders",
        "skill-sources",
        "agent-setting-options",
        "requests",
        "notifications",
        "archived-items",
        "organizations",
    }
)
HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete"})
FETCH_ATTEMPTS = 3

Route = tuple[str, str]

BUILT_IN_AGENT = "sessions.create and sessions.stream take gumball and analytics as the agent id."
SYNC_ONLY = "Managed skill sync runs from the CLI, so client.sync exists only on Gumloop."
CREDIT_CAPS = "Credit caps for roles and usage tiers are set in the app."
ON_BOTH: dict[Route, str] = {
    ("POST", "/agents/gumball/sessions"): BUILT_IN_AGENT,
    ("POST", "/agents/analytics/sessions"): BUILT_IN_AGENT,
    ("GET", "/organizations/{}/roles/credit-limits"): CREDIT_CAPS,
    ("GET", "/organizations/{}/roles/{}/credit-limit"): CREDIT_CAPS,
    ("PUT", "/organizations/{}/roles/{}/credit-limit"): CREDIT_CAPS,
    ("GET", "/organizations/{}/usage-tiers"): CREDIT_CAPS,
    ("GET", "/organizations/{}/usage-tiers/{}/credit-limit"): CREDIT_CAPS,
    ("PUT", "/organizations/{}/usage-tiers/{}/credit-limit"): CREDIT_CAPS,
}
NO_METHOD: dict[str, dict[Route, str]] = {
    "Gumloop": ON_BOTH,
    "AsyncGumloop": {
        **ON_BOTH,
        ("POST", "/skills/sync/plan"): SYNC_ONLY,
        ("POST", "/skills/sync/download"): SYNC_ONLY,
    },
}


def normalize_route(method: str, path: str) -> Route:
    return method.upper(), re.sub(r"\{[^}]*\}", "{}", "/" + path.removeprefix(API_PREFIX).strip("/"))


def is_covered_topic(route: Route) -> bool:
    return not TOPICS.isdisjoint(route[1].split("/"))


def read_path(node: ast.expr) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(part.value) if isinstance(part, ast.Constant) else "{}" for part in node.values)
    return None


def read_call(call: ast.Call) -> Route | None:
    function = call.func
    if not (
        isinstance(function, ast.Attribute)
        and isinstance(function.value, ast.Attribute)
        and function.value.attr == "_client"
        and call.args
    ):
        return None
    if function.attr.startswith("stream"):
        method, path = read_path(call.args[0]), read_path(call.args[1])
    else:
        method, path = function.attr.split("_")[0], read_path(call.args[0])
    return normalize_route(method, path) if method and path else None


def read_sdk_routes() -> dict[str, set[Route]]:
    routes: dict[str, set[Route]] = defaultdict(set)
    for file in RESOURCES.glob("*.py"):
        for node in ast.parse(file.read_text(encoding="utf-8")).body:
            if not isinstance(node, ast.ClassDef):
                continue
            client = "AsyncGumloop" if node.name.startswith("Async") else "Gumloop"
            calls = (read_call(child) for child in ast.walk(node) if isinstance(child, ast.Call))
            routes[client].update(route for route in calls if route)
    return routes


def fetch_text(client: httpx.Client, url: str) -> str:
    for attempt in range(1, FETCH_ATTEMPTS + 1):
        try:
            return client.get(url).raise_for_status().text
        except httpx.HTTPError:
            if attempt == FETCH_ATTEMPTS:
                raise
    raise AssertionError("unreachable")


def read_published_routes() -> set[Route]:
    with httpx.Client(timeout=30, follow_redirects=True) as client, ThreadPoolExecutor(max_workers=8) as pool:
        index = fetch_text(client, DOCS_INDEX)
        pages = sorted(set(re.findall(r"https://docs\.gumloop\.com/api-reference/[^)\s]+\.md", index)))
        texts = list(pool.map(lambda url: fetch_text(client, url), pages))
    operation = re.compile(r"^`{3,}yaml (?:\S+ )?(get|post|put|patch|delete) (/\S+)", re.M | re.I)
    return {normalize_route(method, path) for text in texts for method, path in operation.findall(text)}


def read_spec_routes(file: Path) -> set[Route]:
    paths = json.loads(file.read_text(encoding="utf-8"))["paths"]
    prefix = API_PREFIX if any(path.startswith(API_PREFIX) for path in paths) else ""
    return {
        normalize_route(method, path)
        for path, operations in paths.items()
        if path.startswith(f"{prefix}/")
        for method in operations
        if method in HTTP_METHODS
    }


def find_gaps(api_routes: set[Route], sdk_routes: dict[str, set[Route]]) -> list[str]:
    missing = [
        f"{method} {path} has no method on {client}."
        for client, skipped in NO_METHOD.items()
        for method, path in sorted(filter(is_covered_topic, api_routes - sdk_routes[client] - skipped.keys()))
    ]
    outdated = [
        f"{method} {path} has a method on {client}. Take it out of NO_METHOD."
        for client, skipped in NO_METHOD.items()
        for method, path in sorted(skipped.keys() & sdk_routes[client])
    ]
    return [*missing, *outdated]


def main() -> int:
    parser = argparse.ArgumentParser(description="Fail when the published API has a route the SDK has no method for.")
    parser.add_argument("--spec", type=Path, help="Check an OpenAPI JSON file instead of the published docs.")
    spec = parser.parse_args().spec
    try:
        api_routes = read_spec_routes(spec) if spec else read_published_routes()
    except (httpx.HTTPError, OSError) as error:
        print(f"Could not read the API routes, so nothing was checked: {error}", file=sys.stderr)
        return 2
    checked = sum(map(is_covered_topic, api_routes))
    if not checked:
        print("Found no agent, session, skill, trigger or folder route to check.", file=sys.stderr)
        return 2
    gaps = find_gaps(api_routes, read_sdk_routes())
    for gap in gaps:
        print(gap, file=sys.stderr)
    if gaps:
        print("Add a method in src/gumloop/resources, or give the reason in NO_METHOD.", file=sys.stderr)
        return 1
    print(f"Checked {checked} routes. Each has a method or a stated reason.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
