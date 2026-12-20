#!/usr/bin/env python3
"""Build one plugin ZIP and run all required checks on it."""

import argparse
from pathlib import Path
import subprocess
import sys
from zipfile import BadZipFile

import browser
from package import build
import plugin_check
from runtime import WORDPRESS_IMAGES, check_shortcode, installed_site


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="output path for the ZIP outside the checkout")
    args = parser.parse_args()
    archive = args.zip.resolve()

    try:
        build(archive)
        with installed_site(archive, WORDPRESS_IMAGES["minimum"]) as site:
            check_shortcode(site)
        with installed_site(archive, WORDPRESS_IMAGES["current"]) as site:
            check_shortcode(site)
            plugin_check.run(site)
            browser.run(site)
    except (OSError, ValueError, BadZipFile, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"suite: {error}")


if __name__ == "__main__":
    main()
