"""Read the supported MAINTENANCE prose; absent declarations never become defaults."""

from pathlib import Path
import re
import subprocess


def section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        raise ValueError(f"MAINTENANCE.md: missing {heading} section")
    return match[1]


def require(text, phrases, label):
    for phrase in phrases:
        if phrase not in text:
            raise ValueError(f"MAINTENANCE.md: unsupported or missing {label} declaration: {phrase}")


def ruleset_declaration(body, name, expected, *, optional=False):
    # Match the entire declaration bullet so a contradictory clause cannot also match.
    bullets = (" ".join(bullet.split()) for bullet in re.findall(r"^- [^\n]*(?:\n[ \t]+[^\n]+)*", body, re.M))
    clauses = [bullet for bullet in bullets if f"`{name}`" in bullet]
    if not clauses and optional:
        return False
    if clauses != ["- " + expected]:
        raise ValueError(f"MAINTENANCE.md: unsupported or missing {name} ruleset declaration")
    return True


def source_policy(text):
    changes = " ".join(section(text, "Branches and changes").split())
    require(changes, ["Pull request titles and commit subjects follow Conventional Commits",
                     "optional scope and `!`"], "source policy")
    types = re.search(r"Types are (.*?)\.", changes)
    if not types:
        raise ValueError("MAINTENANCE.md: missing Conventional Commit types")
    names = re.findall(r"`([a-z]+)`", types[1])
    if not names or len(names) != len(set(names)):
        raise ValueError("MAINTENANCE.md: invalid Conventional Commit types")
    return {"types": names}


def settings_policy(text):
    changes_body = section(text, "Branches and changes")
    settings_body = section(text, "GitHub settings")
    ruleset_declaration(
        changes_body, "default branch",
        "Each public repository has an active `default branch` ruleset that blocks deletion and force pushes "
        "and accepts only squash-merged pull requests with passing required checks. Its bypass actor is "
        "`OrganizationAdmin` with `always` mode. The ruleset omits `required_signatures` and `merge_queue`.",
    )
    ruleset_declaration(
        settings_body, "default branch",
        "Each public repository's `default branch` ruleset requires at least one check. "
        "Each repository's CI owns which checks are required.",
    )
    release_repo = "computer-mcp"
    release_tags_declared = ruleset_declaration(
        settings_body, "Immutable release tags",
        f"The `{release_repo}` repository has an active `Immutable release tags` ruleset for `refs/tags/v*` "
        "that blocks updates, deletions and force pushes. It has no bypass actors.",
        optional=True,
    )
    changes = " ".join(changes_body.split())
    settings = " ".join(settings_body.split())
    require(settings, ["Every repository allows only squash merges and deletes merged branches.",
                       "read-only token that cannot approve pull requests.",
                       "Only these GitHub Apps are installed.", "exactly the listed permissions",
                       "installed only on the listed repositories", "subscribes to no events",
                       "No repository and not the organization holds any other Actions secret or variable."], "settings")
    branch = re.search(r"The default branch is `([^`]+)`", changes)
    credential_names = re.search(r"client ID in the `(<credentials>[^`]+)` variable and its private key in the "
                                 r"`(<credentials>[^`]+)` secret", settings)
    if not branch:
        raise ValueError("MAINTENANCE.md: missing default branch")
    if not credential_names:
        raise ValueError("MAINTENANCE.md: missing App credential naming declaration")
    rows = [line.strip().strip("|").split("|") for line in settings_body.splitlines() if line.startswith("|")]
    columns = ["App", "Permissions", "Installed on", "Credentials", "Stored in"]
    if len(rows) < 3 or [cell.strip() for cell in rows[0]] != columns:
        raise ValueError("MAINTENANCE.md: missing GitHub Apps table")
    apps = {}
    for row in rows[2:]:
        try:
            (slug,), permissions, installed, (prefix,), stored = [re.findall(r"`([^`]+)`", cell) for cell in row]
            permissions = dict(permission.split(": ") for permission in permissions)
        except ValueError:
            raise ValueError("MAINTENANCE.md: malformed GitHub Apps row") from None
        if slug in apps or not installed or not stored or not permissions:
            raise ValueError("MAINTENANCE.md: duplicate or incomplete GitHub App")
        apps[slug] = {"permissions": permissions, "installed": sorted(installed), "prefix": prefix, "stored": stored}
    return {"default_branch": branch[1], "apps": apps,
            "release_tags_repository": release_repo if release_tags_declared else None,
            "credential_variable": credential_names[1], "credential_secret": credential_names[2]}


def revision(root, expected, *, offline=False):
    if not re.fullmatch(r"[0-9a-f]{40}", expected):
        raise ValueError("declaration-revision must be a full 40-hex commit SHA")
    if not offline:
        actual = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        if actual != expected:
            raise ValueError("declaration checkout does not match declaration-revision")
    print(f"MAINTENANCE revision: {expected}" + (" (offline fixture)" if offline else ""))
    return read_file(root, "MAINTENANCE.md", None if offline else expected)


def read_file(root, path, revision=None):
    if revision is None:
        return (Path(root) / path).read_text(encoding="utf-8")
    try:
        return subprocess.check_output(["git", "-C", str(root), "show", revision + ":" + path],
                                       stderr=subprocess.DEVNULL).decode("utf-8")
    except subprocess.CalledProcessError:
        raise ValueError(f"{path} is missing at the requested .github revision") from None
