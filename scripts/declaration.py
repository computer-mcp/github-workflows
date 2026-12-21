"""Read the supported MAINTENANCE prose; absent declarations never become defaults."""

from pathlib import Path
import re
import subprocess


def section(text, heading):
    match = re.search(r"^## " + re.escape(heading) + r"\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    if not match:
        raise ValueError(f"MAINTENANCE.md: missing {heading} section")
    return " ".join(match[1].split())


def require(text, phrases, label):
    for phrase in phrases:
        if phrase not in text:
            raise ValueError(f"MAINTENANCE.md: unsupported or missing {label} declaration: {phrase}")


def source_policy(text):
    changes = section(text, "Branches and changes")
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
    changes = section(text, "Branches and changes")
    settings = section(text, "GitHub settings")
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
    raw = text.split("## GitHub settings\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.strip().strip("|").split("|") for line in raw.splitlines() if line.startswith("|")]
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
