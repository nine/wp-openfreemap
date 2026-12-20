"""Run WordPress Plugin Check and enforce its error findings."""

import json
from subprocess import PIPE

from package import SLUG


PLUGIN_CHECK_URL = "https://github.com/WordPress/plugin-check/releases/download/2.2.0/plugin-check.zip"


def run(site):
    site.wp("plugin", "install", PLUGIN_CHECK_URL, "--activate")
    report = site.wp(
        "plugin", "check", SLUG,
        "--require=/var/www/html/wp-content/plugins/plugin-check/cli.php",
        "--categories=general", "--format=strict-json", "--quiet",
        "--fields=file,line,column,type,code,message",
        stdout=PIPE,
    ).stdout.strip()
    findings = json.loads(report) if report else []

    for finding in findings:
        print(
            f"{finding['file']}:{finding['line']}:{finding['column']}: "
            f"{finding['type']} {finding['code']}: {finding['message']}",
            flush=True,
        )
    if any(finding["type"] == "ERROR" for finding in findings):
        raise RuntimeError("Plugin Check reported errors")
    site.wp("plugin", "deactivate", "plugin-check")
    print("Plugin Check passed (General category).", flush=True)
