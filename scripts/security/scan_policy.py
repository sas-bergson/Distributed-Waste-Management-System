"""Local-only DAST target validation and fail-closed scanner report gates."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit

ROOTS = ("services", "frontend", "simulator", "scripts")
SUFFIXES = {
    "python": {".py"},
    "javascript-typescript": {
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".ts",
        ".tsx",
        ".mts",
        ".cts",
    },
}
IGNORED = {"node_modules", ".venv", "venv", "dist", "build", "__pycache__"}


def languages(root: Path) -> list[str]:
    """Return only languages with source present, excluding generated dependencies."""
    present = set()
    for directory in ROOTS:
        for source in (root / directory).rglob("*"):
            if not source.is_file() or IGNORED.intersection(
                source.relative_to(root).parts
            ):
                continue
            for language, suffixes in SUFFIXES.items():
                if source.suffix in suffixes:
                    present.add(language)
    return sorted(present)


def local_target(value: str) -> str:
    """Accept an explicit HTTP loopback origin, never a remote scan destination."""
    parsed = urlsplit(value)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"127.0.0.1", "localhost"}
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or parsed.port is None
        or parsed.port < 1
        or any(character.isspace() for character in value)
        or "\\" in value
    ):
        raise ValueError("DAST target must be http://127.0.0.1:<port> or localhost")
    return value


def sarif_gate(directory: Path) -> int:
    """Block findings, missing reports and unsuccessful analysis invocations."""
    reports = sorted(directory.glob("*.sarif"))
    if not reports:
        raise ValueError("No SARIF reports produced; analysis was not verified")
    count = 0
    for report in reports:
        document = json.loads(report.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ValueError(f"Invalid SARIF document: {report.name}")
        runs = document.get("runs")
        if document.get("version") != "2.1.0" or not isinstance(runs, list) or not runs:
            raise ValueError(f"Invalid SARIF report: {report.name}")
        for run in runs:
            if not isinstance(run, dict):
                raise ValueError(f"Invalid SARIF run: {report.name}")
            invocations = run.get("invocations", [])
            if not isinstance(invocations, list):
                raise ValueError(f"Invalid analysis invocations: {report.name}")
            for invocation in invocations:
                if not isinstance(invocation, dict) or not isinstance(
                    invocation.get("executionSuccessful"), bool
                ):
                    raise ValueError(f"Invalid analysis status: {report.name}")
                if not invocation["executionSuccessful"]:
                    raise ValueError(f"Analysis failed: {report.name}")
                for key in (
                    "toolExecutionNotifications",
                    "toolConfigurationNotifications",
                ):
                    notifications = invocation.get(key, [])
                    if not isinstance(notifications, list) or any(
                        not isinstance(item, dict) for item in notifications
                    ):
                        raise ValueError(
                            f"Invalid analysis notifications: {report.name}"
                        )
                    if any(item.get("level") == "error" for item in notifications):
                        raise ValueError(f"Analysis reported errors: {report.name}")
            results = run.get("results")
            if not isinstance(results, list):
                raise ValueError(f"Missing analysis results: {report.name}")
            count += len(results)
    print(f"CodeQL: {len(reports)} report(s), {count} finding(s)")
    return int(count > 0)


def zap_gate(report: Path, exit_code: int) -> int:
    """ZAP warnings are blocking; scanner errors never count as a clean scan."""
    if exit_code not in {0, 1, 2, 3}:
        raise ValueError(f"Unexpected ZAP exit code: {exit_code}")
    document = json.loads(report.read_text(encoding="utf-8"))
    sites = document.get("site")
    if not isinstance(sites, list) or not sites:
        raise ValueError("ZAP did not report a scanned site")
    alerts = 0
    for site in sites:
        if not isinstance(site.get("alerts"), list):
            raise ValueError("ZAP site has no valid alert list")
        alerts += len(site["alerts"])
    print(f"ZAP: exit={exit_code}, {len(sites)} site(s), {alerts} alert(s)")
    return int(exit_code != 0 or alerts > 0)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("languages").add_argument("root", type=Path)
    commands.add_parser("target").add_argument("url")
    commands.add_parser("sarif").add_argument("directory", type=Path)
    zap = commands.add_parser("zap")
    zap.add_argument("report", type=Path)
    zap.add_argument("exit_code", type=int)
    args = parser.parse_args()
    try:
        if args.command == "languages":
            print(json.dumps(languages(args.root)))
            return 0
        if args.command == "target":
            print(local_target(args.url))
            return 0
        if args.command == "sarif":
            return sarif_gate(args.directory)
        return zap_gate(args.report, args.exit_code)
    except (OSError, ValueError, TypeError, AttributeError) as error:
        parser.exit(2, f"Security verification error: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
