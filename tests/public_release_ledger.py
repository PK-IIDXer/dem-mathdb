"""Pure checks for published package history; no candidate code is executed."""
import ast
import json
import re

NAME = re.compile(r"[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9]+(?:[a-z0-9-]*[a-z0-9])?)+\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
TAG = re.compile(r"beta-[A-Za-z0-9][A-Za-z0-9._-]*\Z")
RENAMED_AT = "beta-2026-11.21"
LEGACY_NAMES = {
    "dem.public.natural_deduction": "dem.public.natural-deduction",
    "dem.public.unique_existence": "dem.public.unique-existence",
    "dem.public.class_relations": "dem.public.class-relations",
}
FIXTURES = ("public-relations-maps-spec.json", "public-algebra-spec.json",
            "public-zfc-mk-spec.json", "public-natural-numbers-spec.json",
            "public-arithmetic-spec.json", "public-groups-spec.json", "public-rings-spec.json",
            "public-integers-spec.json", "public-fields-spec.json", "public-rationals-spec.json",
            "public-orders-spec.json", "public-ordered-rings-spec.json",
            "public-reals-spec.json", "public-real-constructions-spec.json",
            "public-proof-pinning-spec.json")


def identity(key, *, allow_legacy=False):
    if not isinstance(key, str) or key.count("@") != 1:
        raise ValueError(f"R4: invalid release identity: {key!r}")
    name, version = key.split("@")
    if not (NAME.fullmatch(name) or (allow_legacy and name in LEGACY_NAMES)) or not VERSION.fullmatch(version):
        raise ValueError(f"R4: invalid package name/version: {key!r}")
    return name, tuple(map(int, version.split(".")))


def _tags(value):
    if (not isinstance(value, list) or not value or any(
            not isinstance(t, str) or not TAG.fullmatch(t) for t in value)
            or len(value) != len(set(value))):
        raise ValueError("R4: invalid or missing tags")
    return value


def validate_ledger(ledger):
    fields = {"schema_version", "tags", "releases", "legacy_releases", "unfixed_releases", "gaps"}
    if (not isinstance(ledger, dict) or set(ledger) != fields
            or type(ledger["schema_version"]) is not int or ledger["schema_version"] != 2
            or any(not isinstance(ledger[field], dict) for field in
                   ("releases", "legacy_releases", "unfixed_releases"))
            or not isinstance(ledger["gaps"], list)):
        raise ValueError("R4: invalid ledger schema")
    tags = _tags(ledger["tags"])
    positions = {tag: i for i, tag in enumerate(tags)}
    referenced = set()

    def reference(value, legacy=False):
        values = _tags(value)
        if not set(values) <= positions.keys():
            raise ValueError("R4: recorded tag absent from all tags")
        if legacy and (RENAMED_AT not in positions or any(
                positions[t] >= positions[RENAMED_AT] for t in values)):
            raise ValueError("R4: legacy name published after rename")
        referenced.update(values)

    for field in ("releases", "legacy_releases", "unfixed_releases"):
        for key, entry in ledger[field].items():
            name, _ = identity(key, allow_legacy=field != "releases")
            if field == "legacy_releases" and name not in LEGACY_NAMES:
                raise ValueError("R4: legacy name outside fixed allowlist")
            if not isinstance(entry, dict):
                raise ValueError("R4: invalid release entry")
            if field == "unfixed_releases":
                if set(entry) != {"tags"}:
                    raise ValueError("R4: unfixed entry must have tags only")
                reference(entry["tags"], name in LEGACY_NAMES)
            else:
                if set(entry) != {"digests"} or not isinstance(entry["digests"], dict) or not entry["digests"]:
                    raise ValueError("R4: missing digest entries")
                for digest, published_tags in entry["digests"].items():
                    if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                        raise ValueError("R4: invalid digest")
                    reference(published_tags, field == "legacy_releases")
    if ledger["gaps"]:
        reference(ledger["gaps"])
    if referenced != set(tags):
        raise ValueError("R4: all tags must be accounted for")


def check_releases(ledger, releases):
    """R1-R5 over explicit data; return all candidate violations."""
    validate_ledger(ledger)
    if ledger["gaps"]:
        raise ValueError(f"R4: ledger has unreadable published tags: {ledger['gaps']}")
    if not isinstance(releases, dict) or not releases:
        raise ValueError("R4: missing candidate releases")
    errors = []
    for key, digest in releases.items():
        name, version = identity(key)
        if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
            raise ValueError(f"R4: invalid candidate digest: {key}")
        old = ledger["releases"].get(key)
        if old is not None:
            if digest not in old["digests"]:
                errors.append(f"R1: published digest changed: {key}")
            if len(old["digests"]) > 1:
                errors.append(f"R2: permanently retired version: {key}")
        if key in ledger["unfixed_releases"]:
            errors.append(f"R5: digest was not pinned: {key}")
        if old is None:
            for other in ledger["releases"]:
                other_name, other_version = identity(other)
                if other_name == name and version <= other_version:
                    errors.append(f"R3: version does not exceed published version: {key}")
            for other in ledger["unfixed_releases"]:
                other_name, other_version = identity(other, allow_legacy=True)
                if other_name == name and version <= other_version:
                    errors.append(f"R3: version does not exceed unfixed version: {key}")
            for field in ("legacy_releases", "unfixed_releases"):
                for other in ledger[field]:
                    other_name, other_version = identity(other, allow_legacy=True)
                    if LEGACY_NAMES.get(other_name) == name and version <= other_version:
                        errors.append(f"R3: version does not exceed legacy version: {key}")
    return errors


def _source_assignments(source):
    tree = ast.parse(source)
    assignments = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    if target.id in assignments:
                        raise ValueError(f"Ambiguous assignment: {target.id}")
                    assignments[target.id] = node.value
    return tree, assignments


def check_archive_schema(read_text):
    """Validate the literal public seed schema independently of version history."""
    _, assignments = _source_assignments(read_text("dem/db/seeds/public_packages.py"))
    packages = assignments.get("PACKAGES")
    if not isinstance(packages, ast.Tuple) or not packages.elts:
        raise ValueError("Expected nonempty literal PACKAGES tuple")
    for index, entry in enumerate(packages.elts, 1):
        if not isinstance(entry, ast.Dict):
            raise ValueError(f"PACKAGES row {index} must be a literal dict")
        keys = [ast.literal_eval(key) for key in entry.keys]
        if len(set(keys)) != len(keys):
            raise ValueError(f"PACKAGES row {index} contains a duplicate key")
        schema = ast.literal_eval(entry).get("schema_version")
        if type(schema) is not int or schema != 3:
            raise ValueError(f"PACKAGES row {index} must declare integer schema_version 3")


def source_releases(source):
    """Read only literal declarations in each of the three historical formats."""
    tree, assignments = _source_assignments(source)
    if "PACKAGES" in assignments:
        packages = ast.literal_eval(assignments["PACKAGES"])
        if not isinstance(packages, tuple) or not packages:
            raise ValueError("Expected literal PACKAGES tuple")
        rows = [(p["key"], p["name"], p["version"]) for p in packages]
    else:
        groups = ast.literal_eval(assignments["PACKAGE_GROUPS"])
        functions = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "package_name"]
        if len(functions) != 1 or len(functions[0].body) != 1:
            raise ValueError("Expected literal package_name dictionary")
        returned = functions[0].body[0]
        if (not isinstance(returned, ast.Return) or not isinstance(returned.value, ast.Subscript)
                or not isinstance(returned.value.value, ast.Dict)
                or not isinstance(returned.value.slice, ast.Name) or returned.value.slice.id != "key"):
            raise ValueError("Unsupported package_name expression")
        names = ast.literal_eval(returned.value.value)
        if "VERSIONS" in assignments:
            versions = ast.literal_eval(assignments["VERSIONS"])
        else:
            version = ast.literal_eval(assignments["VERSION"])
            versions = {group[0]: version for group in groups}
        rows = [(group[0], names[group[0]], versions[group[0]]) for group in groups]
    if not rows or len({r[0] for r in rows}) != len(rows):
        raise ValueError("Duplicate or missing package keys")
    result = {}
    names = set()
    for _, name, version in rows:
        key = f"{name}@{version}"
        identity(key, allow_legacy=True)
        if name in names:
            raise ValueError("Duplicate package name")
        names.add(name)
        result[key] = None
    return set(result)


def fixture_releases(read_text, *, missing_ok=False):
    releases, used = {}, []
    for filename in FIXTURES:
        path = "tests/fixtures/" + filename
        text = read_text(path)
        if text is None and missing_ok:
            continue
        data = json.loads(text)
        for field in ("digests", "release_digests"):
            pins = data.get(field, {})
            if not isinstance(pins, dict):
                raise ValueError(f"R4: invalid pins: {filename}:{field}")
            if pins:
                used.append(f"{path}:{field}")
            for key, digest in pins.items():
                identity(key, allow_legacy=True)
                if not isinstance(digest, str) or not DIGEST.fullmatch(digest):
                    raise ValueError(f"R4: invalid fixture digest: {key}")
                if key in releases and releases[key] != digest:
                    raise ValueError(f"R1: conflicting fixture pins: {key}")
                releases[key] = digest
    return releases, used


def check_tree(read_text):
    ledger = json.loads(read_text("tests/fixtures/published-releases.json"))
    expected = source_releases(read_text("dem/db/seeds/public_packages.py"))
    releases, _ = fixture_releases(read_text)
    if expected != set(releases):
        raise ValueError("R4: fixture releases do not match source")
    errors = check_releases(ledger, releases)
    if errors:
        raise ValueError("; ".join(errors))
    return releases
