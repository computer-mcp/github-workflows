#!/usr/bin/env python3
"""Enforce the source rules from the requested Computer MCP declaration."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import declaration


ZERO = "0" * 40
PRIVATE_PATH = re.compile(r"/(?:Users|home)/[\w. -]+(?:/|(?=[\s`\"')]|$))|"
                          r"[A-Za-z]:[\\/]Users[\\/][\w. -]+(?:[\\/]|(?=[\s`\"')]|$))")
TASK_REFERENCE = re.compile(r"(?<![\w.-])[.]agent[/\\][^\s`\"'<>]+")
# The agents CLI's instruction units, declaration and lock at the repository root
# are tracked repository guidance; everything else under .agent/ is local task state.
AGENT_FILES = {".agent/agents.yaml", ".agent/agents.resolved"}
AGENT_INSTRUCTIONS = ".agent/instructions/"
# Ignore rules for the whole directory name no task file.
AGENT_PATTERNS = {".agent/*", ".agent/**"}
NESTED_REFERENCE = re.compile(r"[\w.:/\\-][/\\]$")
CONFLICT_MARKER = re.compile(r"^[ \t]*(?:<{7,}|>{7,}|\|{7,})(?:[ \t][^\r\n]*)?\r?$", re.M)
CONFLICT_SEPARATOR = re.compile(r"^[ \t]*={7,}[ \t]*\r?$", re.M)
MARKDOWN_SUFFIXES = {".md", ".mdx", ".markdown"}
SOURCE_SUFFIXES = set("""
    .applescript .bash .c .cc .cjs .clj .cpp .cs .cts .cxx .dart .ex .exs .fish .fs .go
    .h .hpp .hs .java .js .jsx .kt .kts .lua .m .mjs .mm .mts .php .pl .pm .ps1
    .py .pyi .r .rb .rs .scala .sh .sql .swift .ts .tsx .zig .zsh
""".split())
SOURCE_FILENAMES = {"dockerfile", "gnumakefile", "makefile"}
TOOL_IDENTITIES = json.loads((Path(__file__).resolve().parents[1] / "data/attribution-tools.json").read_text())


def inventory_pattern(value, separator=r"[ \t]+"):
    return separator.join(re.escape(part) for part in re.split(r"[ \t]+", value))


TOOL_NAMES = re.compile(r"(?:" + "|".join(inventory_pattern(name) for name in TOOL_IDENTITIES["names"]) + r")\b", re.I)
BARE_TOOL_NAMES = re.compile(
    r"\b(?:" + "|".join(inventory_pattern(name) for name in TOOL_IDENTITIES["names"] if name != "AI") + r")\b",
    re.I,
)
TOOL_EMAILS = {email.casefold() for email in TOOL_IDENTITIES["emails"]}
ATTRIBUTION = re.compile(
    r"(?:\b(?:" + "|".join(inventory_pattern(phrase, r"(?:[ \t]+|-)")
                             for phrase in TOOL_IDENTITIES["phrases"]) +
    r")\b[ \t]*:?|" + "|".join(re.escape(prefix) for prefix in TOOL_IDENTITIES["prefixes"]) + r")[ \t]*",
    re.I,
)


def tool_identity(value, *, coauthor=False):
    emails = re.findall(r"[\w.+-]+@[\w.-]+", value)
    # Markdown emphasis and links may wrap an attribution's named identity.
    value = re.sub(r"[`*_]", "", value.strip())
    value = re.sub(r"\[([^]\n]+)\]\([^\n)]*\)", r"\1", value)
    name = value.split("<", 1)[0].strip()
    if re.search(r"[\w-]+\[bot\](?=$|[\s<(.,;])", name, re.I):
        return True
    if any(email.casefold() in TOOL_EMAILS for email in emails):
        return True
    if coauthor and emails:
        # Match a complete product identity so a shared first name can belong to a human co-author.
        return bool(TOOL_NAMES.fullmatch(name))
    return bool(TOOL_NAMES.match(value))


def attribution(text):
    return any(tool_identity(text[match.end():].split("\n", 1)[0],
                             coauthor=match.group().lower().startswith("co-authored-by"))
               for match in ATTRIBUTION.finditer(text))


def task_state(reference, *, path=False):
    reference = reference.replace("\\", "/")
    if ".." in reference.split("/"):
        return True
    if not path:
        reference = reference.rstrip(".,;:)]")
        if reference in AGENT_PATTERNS:
            return False
    if reference in AGENT_FILES:
        return False
    if reference.startswith(AGENT_INSTRUCTIONS):
        return ".agent" in reference[len(AGENT_INSTRUCTIONS):].split("/")
    return True


def task_reference(text, *, path=False):
    if path and ".agent" in Path(text).parts:
        return task_state(text, path=True)
    # A reference inside a longer path, such as another directory's agent folder or a
    # parent-directory path, is not the repository's own guidance; a lone leading slash
    # anchors an ignore rule.
    return any(NESTED_REFERENCE.search(text[:match.start()]) or task_state(match.group())
               for match in TASK_REFERENCE.finditer(text))


def content_findings(label, text, *, path=False, restrict_names=False, allow_setext=False):
    findings = []
    if PRIVATE_PATH.search(text):
        findings.append(f"{label}: private machine path")
    if task_reference(text, path=path):
        findings.append(f"{label}: reference to local task state")
    if CONFLICT_MARKER.search(text) or (not allow_setext and CONFLICT_SEPARATOR.search(text)):
        findings.append(f"{label}: merge conflict marker")
    if attribution(text):
        findings.append(f"{label}: tool or agent attribution")
    elif restrict_names and BARE_TOOL_NAMES.search(text):
        findings.append(f"{label}: tool name")
    return findings


def message_findings(label, message, policy):
    subject = message.split("\n", 1)[0]
    types = "|".join(re.escape(value) for value in policy["types"])
    pattern = rf"(?:{types})(?:\([^()\r\n]+\))?!?: \S[^\r\n]*"
    findings = []
    if not re.fullmatch(pattern, subject) or subject.rstrip() != subject:
        findings.append(f"{label}: expected a Conventional Commit subject")
    findings += content_findings(label, subject, restrict_names=True)
    findings += content_findings(label, message.partition("\n")[2])
    return findings


def git(root, *args, binary=False):
    result = subprocess.check_output(["git", "-C", str(root), *args], stdin=subprocess.DEVNULL)
    return result if binary else result.decode("utf-8", errors="replace")


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{40}", value) or value == ZERO:
        raise ValueError("policy requires full, nonzero source commit SHAs")
    return value


def source_file(path, blob):
    file = Path(path)
    return (file.suffix.lower() in SOURCE_SUFFIXES or file.name.lower() in SOURCE_FILENAMES
            or not file.suffix and blob.startswith(b"#!"))


def added_findings(patch, path, *, restrict_names=False):
    findings, number = [], None
    allow_setext = Path(path).suffix.lower() in MARKDOWN_SUFFIXES
    for line in patch.split("\n"):
        if match := re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", line):
            number = int(match[1])
        elif number is not None and line.startswith("+"):
            findings += content_findings(f"{path}:{number}", line[1:], restrict_names=restrict_names,
                                         allow_setext=allow_setext)
            number += 1
        elif number is not None and line.startswith(" "):
            number += 1
    return findings


def check(root, event, event_name, policy):
    findings = []
    if event_name == "pull_request":
        pr = event["pull_request"]
        head, base = sha(pr["head"]["sha"]), sha(pr["base"]["sha"])
        title = pr["title"]
        if "\n" in title or "\r" in title:
            findings.append("PR title: expected one line")
        findings += message_findings("PR title", title, policy)
        findings += content_findings("PR body", pr.get("body") or "")
        comparison = git(root, "merge-base", base, head).strip()
    elif event_name == "merge_group":
        head, base = sha(event["merge_group"]["head_sha"]), sha(event["merge_group"]["base_sha"])
        comparison = base
    elif event_name == "push":
        if event.get("deleted"):
            print("PASS source policy: branch deletion has no added content")
            return []
        head = sha(event["after"])
        base = event["before"]
        if base == ZERO:
            base = None
            comparison = git(root, "hash-object", "-t", "tree", "--stdin", binary=False).strip()
        else:
            comparison = sha(base)
    else:
        raise ValueError("policy requires pull_request, merge_group or push")
    if event_name != "merge_group":
        commits = [head] if base is None else git(root, "rev-list", "--reverse", base + ".." + head).splitlines()
        for commit in commits:
            message = git(root, "show", "-s", "--format=%B", commit)
            findings += message_findings(commit, message, policy)
    paths = git(root, "diff", "--name-only", "--no-renames", "--diff-filter=ACMT", "-z", comparison, head, "--").split("\0")
    for path in filter(None, paths):
        findings += content_findings(path, path, path=True)
        if git(root, "--literal-pathspecs", "ls-tree", head, "--", path).startswith("160000 "):
            continue
        blob = git(root, "cat-file", "blob", head + ":" + path, binary=True)
        if b"\0" in blob[:8000]:
            continue
        patch = git(root, "--literal-pathspecs", "diff", "--text", "--no-ext-diff", "--no-textconv", "--no-color",
                    "--no-renames", "--unified=0", comparison, head, "--", path)
        findings += added_findings(patch, path, restrict_names=source_file(path, blob))
    return findings


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--declaration-root", type=Path, required=True)
    parser.add_argument("--declaration-revision", required=True)
    parser.add_argument("--event", type=Path, default=os.environ.get("GITHUB_EVENT_PATH"))
    parser.add_argument("--event-name", default=os.environ.get("GITHUB_EVENT_NAME"))
    parser.add_argument("--offline", action="store_true", help="Read a fixture declaration without checking its Git revision")
    args = parser.parse_args(argv)
    try:
        text = declaration.revision(args.declaration_root, args.declaration_revision, offline=args.offline)
        policy = declaration.source_policy(text)
        if not args.event:
            raise ValueError("event file is required")
        findings = check(args.root, json.loads(Path(args.event).read_text()), args.event_name, policy)
        for finding in findings:
            print("FAIL " + " ".join(finding.splitlines()))
        if not findings:
            print("PASS source policy")
        return int(bool(findings))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print("FAIL policy could not complete: " + " ".join(str(error).splitlines()), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
