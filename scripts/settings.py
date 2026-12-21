"""Compare the settings declared in Computer MCP's MAINTENANCE with GET data."""

from github_api import Unavailable


READ_ONLY = {"default_workflow_permissions": "read", "can_approve_pull_request_reviews": False}
MERGES = {"allow_squash_merge": True, "allow_merge_commit": False,
          "allow_rebase_merge": False, "delete_branch_on_merge": True}
RULES = {"deletion", "non_fast_forward", "pull_request", "required_status_checks"}
TAG_RULES = {"deletion", "non_fast_forward", "update"}


def compare(label, expected, actual):
    result = []
    if not isinstance(actual, dict):
        return [f"UNKNOWN {label}: expected an object response"]
    for key, value in expected.items():
        if key not in actual:
            result.append(f"UNKNOWN {label}.{key}: field unavailable")
        elif type(actual[key]) is not type(value) or actual[key] != value:
            result.append(f"DRIFT {label}.{key}: expected {value!r}; observed {actual[key]!r}")
    return result


def ruleset_findings(repo, ruleset, *, target):
    label = f"{repo}.{ruleset['name']}"
    branch = target == "branch"
    actors = ruleset.get("bypass_actors")
    if isinstance(actors, list) and all(isinstance(actor, dict) for actor in actors):
        # GitHub ignores the ID for organization administrators.
        ruleset = {**ruleset, "bypass_actors": [
            {key: actor[key] for key in ("actor_type", "bypass_mode") if key in actor} for actor in actors
        ]}
    bypass = [{"actor_type": "OrganizationAdmin", "bypass_mode": "always"}] if branch else []
    findings = compare(label, {"target": target, "enforcement": "active", "bypass_actors": bypass}, ruleset)
    findings += compare(label + ".ref_name", {"include": ["~DEFAULT_BRANCH" if branch else "refs/tags/v*"], "exclude": []},
                        ruleset.get("conditions", {}).get("ref_name"))
    entries = ruleset.get("rules")
    if not isinstance(entries, list) or any(not isinstance(rule, dict) or "type" not in rule for rule in entries):
        return findings + [f"UNKNOWN {label}: rules unavailable"]
    rules = {rule["type"]: rule.get("parameters", {}) for rule in entries}
    if len(rules) != len(entries):
        findings.append(f"DRIFT {label}: duplicate rule types")
    expected = RULES if branch else TAG_RULES
    for missing in sorted(expected - rules.keys()):
        findings.append(f"DRIFT {label}: missing {missing}")
    for extra in sorted(rules.keys() - expected):
        findings.append(f"DRIFT {label}: unexpected {extra}")
    if branch and "pull_request" in rules:
        findings += compare(label + ".pull_request", {"allowed_merge_methods": ["squash"]}, rules["pull_request"])
    if branch and "required_status_checks" in rules:
        checks = rules["required_status_checks"].get("required_status_checks")
        if (not isinstance(checks, list) or not checks or
                any(not isinstance(item.get("context"), str) or not item["context"].strip() for item in checks)):
            findings.append(f"DRIFT {label}: requires no valid checks")
    return findings


def check(api, organization, declaration, repositories):
    findings = []

    def observe(function):
        try:
            findings.extend(function())
        except (Unavailable, KeyError, TypeError, AttributeError) as error:
            findings.append("UNKNOWN " + (str(error) if isinstance(error, Unavailable) else "incomplete settings response"))

    def names(path, key):
        return sorted(item["name"] for item in api.collection(path, key))

    def credential_findings(root, expected):
        result = []
        for kind in ("secrets", "variables"):
            result += compare(root, {kind: sorted(expected.get(kind, []))}, {kind: names(root + "/actions/" + kind, kind)})
        return result

    credentials = {}
    apps = declaration["apps"]
    for app in apps.values():
        for repo in app["stored"]:
            expected = credentials.setdefault(repo, {"secrets": set(), "variables": set()})
            expected["secrets"].add(declaration["credential_secret"].replace("<credentials>", app["prefix"]))
            expected["variables"].add(declaration["credential_variable"].replace("<credentials>", app["prefix"]))
    root = "orgs/" + organization
    observe(lambda: compare("organization.workflow_token", READ_ONLY, api.get(root + "/actions/permissions/workflow")))
    observe(lambda: credential_findings(root, {}))
    repo_names = {repo["name"] for repo in repositories}
    declared = set(credentials).union(*(app["installed"] for app in apps.values()))
    release_tags_repository = declaration["release_tags_repository"]
    if release_tags_repository:
        declared.add(release_tags_repository)
    findings.extend(f"DRIFT {repo}: declared in MAINTENANCE but absent from organization" for repo in sorted(declared - repo_names))

    def repository_findings(repo):
        name = repo["name"]
        root = f"repos/{organization}/{name}"
        detail = api.get(root)
        result = compare(name, {**MERGES, "default_branch": declaration["default_branch"]}, detail)
        observe(lambda: compare(name + ".workflow_token", READ_ONLY, api.get(root + "/actions/permissions/workflow")))
        observe(lambda: credential_findings(root, credentials.get(name, {})))
        rulesets = api.collection(root + "/rulesets?includes_parents=true")
        branch_rulesets = []
        tag_rulesets = []
        for item in rulesets:
            source = item.get("source")
            owned = item.get("source_type") == "Repository" and source == f"{organization}/{name}"
            if owned:
                endpoint = root + f"/rulesets/{item['id']}"
            elif item.get("source_type") == "Organization" and source == organization:
                endpoint = f"orgs/{organization}/rulesets/{item['id']}"
            else:
                raise Unavailable(f"{name}: unknown ruleset source")
            ruleset = api.get(endpoint)
            if owned and ruleset["name"] == "default branch":
                branch_rulesets.append(ruleset)
            elif owned and ruleset["name"] == "Immutable release tags":
                tag_rulesets.append(ruleset)
            elif ruleset["target"] == "branch" and ruleset["enforcement"] == "active":
                for rule in ruleset["rules"]:
                    if rule["type"] in {"merge_queue", "required_signatures"}:
                        result.append(f"DRIFT {name}.{ruleset['name']}: unexpected {rule['type']}")
        if len(branch_rulesets) != 1:
            result.append(f"DRIFT {name}: expected one owned default branch ruleset; observed {len(branch_rulesets)}")
        else:
            result += ruleset_findings(name, branch_rulesets[0], target="branch")
        if name == release_tags_repository:
            if len(tag_rulesets) == 1:
                result += ruleset_findings(name, tag_rulesets[0], target="tag")
            else:
                result.append(f"DRIFT {name}: expected one owned Immutable release tags ruleset; observed {len(tag_rulesets)}")
        elif tag_rulesets:
            result.append(f"DRIFT {name}: unexpected Immutable release tags ruleset")
        return result

    for repo in repositories:
        observe(lambda repo=repo: repository_findings(repo))

    def app_findings():
        result = []
        installed_list = api.collection(f"orgs/{organization}/installations", "installations")
        installed = {item["app_slug"]: item for item in installed_list}
        if len(installed) != len(installed_list):
            result.append("DRIFT organization: duplicate App installations")
        result.extend(f"DRIFT {slug}: installed but undeclared" for slug in sorted(installed.keys() - apps.keys()))
        for slug, app in apps.items():
            installation = installed.get(slug)
            if installation is None:
                result.append(f"DRIFT {slug}: not installed")
                continue
            permissions = {key: value for key, value in installation["permissions"].items() if key != "metadata"}
            result += compare(slug, {"permissions": app["permissions"], "events": [], "repository_selection": "selected"},
                              {**installation, "permissions": permissions})
            try:
                selected = names(f"user/installations/{installation['id']}/repositories", "repositories")
            except Unavailable as error:
                if error.status in {403, 404}:
                    result.append(f"INFO {slug}: this credential cannot verify the selected repository names "
                                  f"(HTTP {error.status})")
                else:
                    result.append(f"UNKNOWN {error}")
            else:
                result += compare(slug, {"repositories": app["installed"]}, {"repositories": selected})
        return result

    observe(app_findings)
    return findings
