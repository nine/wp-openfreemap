"""Run the Chromium smoke test beside the disposable WordPress site."""

import subprocess

from package import ROOT


PLAYWRIGHT_VERSION = "1.66.1"
PLAYWRIGHT_IMAGE = f"mcr.microsoft.com/playwright:v{PLAYWRIGHT_VERSION}-noble"


def run(site):
    pages = []
    for title, content in (
        ("OpenFreeMap smoke test", '<!-- wp:shortcode -->\n[openfreemap popup_text="Local test popup"]\n<!-- /wp:shortcode -->'),
        ("Map-free smoke test", "This page contains no map."),
    ):
        page_id = site.wp(
            "post", "create", "--post_type=page", "--post_status=publish",
            f"--post_title={title}", f"--post_content={content}", "--porcelain",
            capture_output=True,
        ).stdout.strip()
        pages.append(f"{site.url}/?page_id={int(page_id)}")

    name = f"{site.site}-browser"
    site.container(
        "create", "--name", name, "--network", site.network, "--init", "--shm-size=256m",
        PLAYWRIGHT_IMAGE, "sh", "-ec",
        'cd /tmp && npm install --no-audit --no-fund --ignore-scripts "$1" && node browser.cjs "$2" "$3"',
        "browser", f"playwright-core@{PLAYWRIGHT_VERSION}", *pages,
    )
    try:
        for filename in ("browser.cjs", "style.json"):
            site.container("cp", str(ROOT / "ci" / filename), f"{name}:/tmp/{filename}")
        site.container("start", "--attach", name)
        status = site.container("inspect", "--format", "{{.State.ExitCode}}", name, capture_output=True)
        if status.stdout.strip() != "0":
            raise RuntimeError(f"Chromium smoke test exited with code {status.stdout.strip()}")
    finally:
        subprocess.run(
            [site.engine, "rm", "--force", "--volumes", name],
            stdout=subprocess.DEVNULL, check=False,
        )
