#!/usr/bin/env python3
"""Fail when an open Dependabot PR exceeds its review age budget.

Uses the authenticated gh CLI and ruamel.yaml for group configuration. All API calls are
read-only and paginated. GITHUB_REPOSITORY selects the repository;
DEPENDABOT_MAX_OPEN_DAYS defaults to 14. CI_VERBOSE=true logs candidate ages.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from ruamel.yaml import YAML, YAMLError

from github_retry import gh

DEPENDABOT_LOGIN = "dependabot[bot]"


def annotation(message: str, level: str = "error") -> None:
    """Escape API-sourced text so it stays within one workflow annotation."""
    escaped = message.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    print(f"::{level} title=Dependabot health::{escaped}")


def fetch_open_pulls(repository: str) -> list[dict]:
    pages = json.loads(gh(
        "api", "--method", "GET", "--paginate", "--slurp",
        f"repos/{repository}/pulls?state=open&per_page=100",
    ))
    if not isinstance(pages, list) or not pages or any(not isinstance(page, list) for page in pages):
        raise ValueError("Expected paginated arrays of open pull requests")
    pulls = [pull for page in pages for pull in page]
    if any(not isinstance(pull, dict) for pull in pulls):
        raise ValueError("Expected pull request objects")
    return pulls


def configured_groups(path: Path) -> set[str] | None:
    """Require positive evidence of removal. Ambiguous configuration stays strict."""
    try:
        config = YAML(typ="safe").load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, YAMLError):
        return None
    if not isinstance(config, dict) or config.get("version") != 2:
        return None
    updates = config.get("updates")
    groups = config.get("multi-ecosystem-groups", {})
    if not isinstance(updates, list) or not updates or not isinstance(groups, dict):
        return None

    def scheduled(entry):
        schedule = entry.get("schedule")
        return isinstance(schedule, dict) and schedule.get("interval") in (
            "daily", "weekly", "monthly", "quarterly", "semiannually", "yearly", "cron"
        )

    for name, group in groups.items():
        if not isinstance(name, str) or not isinstance(group, dict) or not scheduled(group):
            return None
    names = set(groups)
    for update in updates:
        if not isinstance(update, dict) or not update.get("package-ecosystem"):
            return None
        if not (update.get("directory") or update.get("directories")):
            return None
        local = update.get("groups", {})
        if not isinstance(local, dict) or not all(isinstance(key, str) for key in local):
            return None
        names.update(local)
        if "multi-ecosystem-group" in update:
            name = update["multi-ecosystem-group"]
            if not isinstance(name, str) or name not in groups:
                return None
        elif not scheduled(update):
            return None
    return names


def retired_group(pull: dict, groups: set[str] | None) -> bool:
    if groups is None or pull.get("mergeable") is False or pull.get("mergeable_state") == "dirty":
        return False
    match = re.fullmatch(
        r'Bump the "([A-Za-z0-9_-]+)" group with [1-9][0-9]* updates? across multiple ecosystems',
        pull.get("title", ""),
    )
    if not match:
        return False
    slug = match[1].replace("-", "_")
    if any(name.replace("-", "_") == slug for name in groups):
        return False
    ref = (pull.get("head") or {}).get("ref", "")
    return bool(re.fullmatch(rf"dependabot/{slug}-[0-9a-f]{{10}}", ref))


def open_bot_pulls(pulls: list[dict], now: datetime):
    for pull in pulls:
        if pull.get("state") not in ("open", "closed"):
            raise ValueError("Missing or invalid pull request state")
        if "user" not in pull:
            raise ValueError("Missing pull request author")
        author = pull["user"]
        if author is None:  # GitHub retains PRs from deleted accounts.
            continue
        login = author.get("login") if isinstance(author, dict) else None
        if not isinstance(login, str) or not login.strip():
            raise ValueError("Invalid pull request author login")
        if pull["state"] != "open" or login != DEPENDABOT_LOGIN:
            continue
        created = datetime.fromisoformat(pull["created_at"].replace("Z", "+00:00"))
        if created.tzinfo is None:
            raise ValueError(f"PR #{pull['number']} has no creation timezone")
        age = now - created
        if os.environ.get("CI_VERBOSE", "").lower() == "true":
            print(f"Dependabot PR #{pull['number']}: {age.total_seconds() / 86400:.2f} days open")
        yield pull, age


def stale_pulls(pulls: list[dict], now: datetime, max_open_days: int) -> list[tuple[dict, float]]:
    return [(pull, age.total_seconds() / 86400) for pull, age in open_bot_pulls(pulls, now)
            if age > timedelta(days=max_open_days)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", ""))
    parser.add_argument("--max-open-days", default=os.environ.get("DEPENDABOT_MAX_OPEN_DAYS", "14"))
    parser.add_argument("--config", type=Path, help="Matching Dependabot config for retired group notices")
    args = parser.parse_args(argv)
    try:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", args.repository):
            raise ValueError("Set GITHUB_REPOSITORY or --repository to owner/repo")
        max_days = int(args.max_open_days)
        if max_days <= 0:
            raise ValueError("DEPENDABOT_MAX_OPEN_DAYS must be a positive integer")
        pulls = fetch_open_pulls(args.repository)
        groups = configured_groups(args.config) if args.config else None
        if args.config and groups is None:
            annotation("Cannot confirm configured groups. Enforcing the age limit for all PRs.", "warning")
        stale = []
        retired = 0
        rebase_failures = 0
        for pull, duration in open_bot_pulls(pulls, datetime.now(timezone.utc)):
            banners = (pull.get("body") or "").count("Dependabot is rebasing this PR")
            if banners > 2:
                rebase_failures += 1
                annotation(f"#{pull['number']} has {banners} unfinished rebase banners. "
                           f"Review the stalled rebase: {pull['html_url']}")
            if duration <= timedelta(days=max_days):
                continue
            age = duration.total_seconds() / 86400
            if retired_group(pull, groups):
                retired += 1
                annotation(f"Retired multi-ecosystem group on #{pull['number']} {pull['title']} "
                           f"({age:.2f} days): {pull['html_url']}. Review and close if obsolete.", "notice")
                continue
            stale.append(pull)
            annotation(
                f"#{pull['number']} {pull['title']} has been open for {age:.2f} days "
                f"(limit {max_days}): {pull['html_url']}. "
                "Review and merge it if current, or close it if obsolete so Dependabot can propose fresh updates."
            )
    except (OSError, RuntimeError, ValueError, KeyError, TypeError, OverflowError) as error:
        annotation(f"Health check could not complete: {error}")
        return 1
    if stale:
        print(f"{len(stale)} stale Dependabot pull request(s).")
        return 1
    if rebase_failures:
        return 1
    if retired:
        print(f"{retired} overdue retired group PR(s) need review.")
        return 0
    print(f"No open Dependabot pull requests older than {max_days} days.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
