#!/usr/bin/env python3
"""Install and activate the plugin ZIP on a disposable WordPress site."""

import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from urllib.request import urlretrieve
from uuid import uuid4
from zipfile import BadZipFile

import browser
from package import ROOT, SLUG, verify
import plugin_check


WORDPRESS_IMAGES = {
    "minimum": "docker.io/library/wordpress:7.1-php8.4-apache",
    "current": "docker.io/library/wordpress:7.2-php8.6-apache",
}
DATABASE_IMAGE = "docker.io/library/mariadb:11.4"
WP_CLI_URL = "https://raw.githubusercontent.com/wp-cli/builds/gh-pages/phar/wp-cli.phar"


class WordPress:
    def __init__(self):
        self.engine = os.environ.get("CONTAINER_ENGINE", "docker")
        name = f"openfreemap-{uuid4().hex[:12]}"
        self.network = name
        self.database = f"{name}-db"
        self.site = f"{name}-wp"

    def container(self, *args, **kwargs):
        return subprocess.run([self.engine, *args], check=True, text=True, **kwargs)

    def wp(self, *args, **kwargs):
        return self.container(
            "exec", self.site, "php", "/tmp/wp-cli.phar", "--allow-root", *args, **kwargs
        )

    def copy(self, source, destination):
        self.container("cp", str(source), f"{self.site}:{destination}")

    def wait_for(self, container, *command):
        deadline = monotonic() + 90
        while monotonic() < deadline:
            result = subprocess.run(
                [self.engine, "exec", container, *command], capture_output=True, text=True
            )
            if result.returncode == 0:
                return
            sleep(1)
        self.container("logs", container)
        raise RuntimeError(f"{container} did not become ready: {result.stderr.strip()}")


@contextmanager
def installed_site(archive, image):
    site = WordPress()
    site.container("pull", image)
    site.container("pull", DATABASE_IMAGE)
    image_id, *digests = site.container(
        "image", "inspect", "--format", "{{.Id}} {{range .RepoDigests}}{{.}} {{end}}",
        image, capture_output=True,
    ).stdout.split()
    print(f"WordPress image: {image} ({', '.join(digests)})", flush=True)

    with TemporaryDirectory() as temp:
        cli = Path(temp) / "wp-cli.phar"
        urlretrieve(WP_CLI_URL, cli)
        site.container("network", "create", site.network)
        try:
            site.container(
                "run", "--detach", "--name", site.database, "--network", site.network,
                "--env", "MARIADB_DATABASE=wordpress",
                "--env", "MARIADB_USER=wordpress",
                "--env", "MARIADB_PASSWORD=wordpress",
                "--env", "MARIADB_RANDOM_ROOT_PASSWORD=1",
                DATABASE_IMAGE,
            )
            site.wait_for(site.database, "healthcheck.sh", "--connect", "--innodb_initialized")
            site.container(
                "run", "--detach", "--name", site.site, "--network", site.network,
                "--env", f"WORDPRESS_DB_HOST={site.database}",
                "--env", "WORDPRESS_DB_NAME=wordpress",
                "--env", "WORDPRESS_DB_USER=wordpress",
                "--env", "WORDPRESS_DB_PASSWORD=wordpress",
                image_id,
            )
            site.url = f"http://{site.site}"
            site.wait_for(site.site, "test", "-s", "/var/www/html/wp-config.php")
            site.copy(cli, "/tmp/wp-cli.phar")
            site.wp(
                "core", "install", f"--url={site.url}", "--title=OpenFreeMap CI",
                "--admin_user=ci", f"--admin_password={uuid4().hex}",
                "--admin_email=ci@example.test", "--skip-email",
            )
            version = site.wp("core", "version", capture_output=True).stdout.strip()
            php = site.container(
                "exec", site.site, "php", "-r", "echo PHP_VERSION;", capture_output=True
            ).stdout
            print(f"WordPress {version} / PHP {php}", flush=True)
            site.copy(archive, "/tmp/plugin.zip")
            site.wp("plugin", "install", "/tmp/plugin.zip", "--activate")
            site.wp("plugin", "is-active", SLUG)
            print(f"{SLUG} is active", flush=True)
            yield site
        finally:
            for name in (site.site, site.database):
                subprocess.run(
                    [site.engine, "rm", "--force", "--volumes", name],
                    stdout=subprocess.DEVNULL, check=False,
                )
            subprocess.run(
                [site.engine, "network", "rm", site.network],
                stdout=subprocess.DEVNULL, check=False,
            )


def check_shortcode(site):
    site.copy(ROOT / "ci/shortcode.php", "/tmp/shortcode.php")
    site.wp("eval-file", "/tmp/shortcode.php")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, help="path to the plugin ZIP")
    parser.add_argument("--stack", choices=WORDPRESS_IMAGES, default="current")
    parser.add_argument("--image", help="override the stack with an exact WordPress image digest")
    parser.add_argument("--check", choices=("activation", "shortcode", "plugin-check", "browser"), default="activation")
    args = parser.parse_args()

    try:
        archive = args.zip.resolve()
        verify(archive)
        with installed_site(archive, args.image or WORDPRESS_IMAGES[args.stack]) as site:
            if args.check == "shortcode":
                check_shortcode(site)
            elif args.check == "plugin-check":
                plugin_check.run(site)
            elif args.check == "browser":
                browser.run(site)
    except (OSError, ValueError, BadZipFile, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(f"runtime: {error}")


if __name__ == "__main__":
    main()
