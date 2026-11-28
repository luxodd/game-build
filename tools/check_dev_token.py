"""Refuse a project that carries a Luxodd developer debug token where a build could pick it up.

usage: check_dev_token.py <project-dir> [--report out.json]

Plugin 1.3.0-rc.3 moved the Editor developer token out of runtime assets into the project's
local UserSettings/LuxoddDeveloperSettings.json, and its own pre-build guard clears legacy token
values from NetworkSettingsDescriptor assets. This is the CI side of the same rule: it never
rewrites anything, it fails when
  * any .asset under Assets/ has a non-empty DeveloperDebugToken (pre-1.3 field name) or
    legacyDeveloperDebugToken (1.3.0-rc.3 migration field), or
  * the checkout contains UserSettings/LuxoddDeveloperSettings.json (a committed local token).
Values are never printed: the report names the file and field only.
"""
import json, os, re, sys

FIELD = re.compile(rb"^\s*(<DeveloperDebugToken>k__BackingField|legacyDeveloperDebugToken|DeveloperDebugToken):[ \t]*(.*)$", re.M)
LOCAL_SETTINGS = os.path.join("UserSettings", "LuxoddDeveloperSettings.json")

def is_empty(raw):
    v = raw.strip()
    return v in (b"", b"''", b'""', b"~", b"null")

def scan(project):
    findings = []
    assets = os.path.join(project, "Assets")
    for root, dirs, files in os.walk(assets):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in files:
            if not name.endswith(".asset"):
                continue
            path = os.path.join(root, name)
            with open(path, "rb") as f:
                data = f.read()
            for m in FIELD.finditer(data):
                if not is_empty(m.group(2)):
                    findings.append({"file": os.path.relpath(path, project).replace(os.sep, "/"),
                                     "field": m.group(1).decode()})
    if os.path.exists(os.path.join(project, LOCAL_SETTINGS)):
        findings.append({"file": LOCAL_SETTINGS.replace(os.sep, "/"), "field": "DeveloperDebugToken"})
    return findings

def main(argv):
    if not argv or argv[0].startswith("-"):
        raise SystemExit(__doc__)
    project, report = argv[0], None
    if "--report" in argv:
        report = argv[argv.index("--report") + 1]
    findings = scan(project)
    if report:
        with open(report, "w") as f:
            json.dump({"passed": not findings, "findings": findings}, f, indent=1)
    for item in findings:
        print(f"::error file={item['file']}::developer debug token is set ({item['field']}); "
              "remove it (plugin 1.3.0-rc.3 keeps it in local UserSettings only)")
    if findings:
        return 1
    print("no developer debug token in project assets")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
