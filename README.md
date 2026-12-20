# WP OpenFreeMap - OpenFreeMap WordPress Plugin

A [WordPress plugin](https://wordpress.org/plugins) that renders [OpenFreeMap](https://openfreemap.org) using [MapLibre GL](https://maplibre.org).

## Installation
Requires **WordPress 7.1 or later** and **PHP 8.4 or later**. If your site runs
an older version of either, upgrade it before installing this release or stay
on a compatible earlier plugin release.

1. Upload the plugin to your `/wp-plugins/` directory
2. Activate the plugin through the 'Plugins' menu in WordPress

## Basic Usage
Once activated you can render [OpenFreeMap](https://openfreemap.org) map widgets using the shortcode
```
[openfreemap [options...]]
```
The options are as follows
- `lat`  
   Vertical center of the map (default: `47.1092664`)
- `lon`  
   Horizontal center of the map (default: `12.3453356`)
- `zoom`  
   Initial zoom of the map (default: `16.5`)
- `color`  
   Marker color in hex notation, e.g. `#ff0000` (default: `#ff0000`)
- `height`  
   Height of the map widget in CSS notation (default: `450px`)
- `popup_text`  
   HTML content shown in a popup attached to the marker (default: none)
- `style`  
   Map style, one of `bright`, `dark`, `fiord`, `liberty`, `positron` (default: `bright`)

## Build and verify the plugin ZIP

From a Git checkout of the plugin, use Git and Python 3.9+:

```sh
python3 ci/package.py build ../wp-openfreemap.zip
python3 ci/package.py verify ../wp-openfreemap.zip
```

If your surrounding workspace provides the Makefile, run `make` from that
workspace root to build the same `wp-openfreemap.zip` there.

The build uses `git archive` and prints the exact commit it packaged. Commit
changes before building: staged, unstaged, and untracked changes are excluded.
Use `.gitattributes` to exclude development files and update `PACKAGE_FILES`
in `ci/package.py` when adding or removing files that need to ship.

The build verifies the ZIP before writing it outside the checkout. The
`verify` command applies the same checks to an existing ZIP: integrity, exact
contents, and explicit Unix permissions (`0755` for directories, `0644` for
files). `.distignore` is still available for manual `wp dist-archive` builds.

## Check installation and activation

Use Python 3.9+ and Docker with its daemon running, or set
`CONTAINER_ENGINE=podman` to use Podman. The commands pull the official
WordPress and MariaDB images from Docker Hub and fetch WP-CLI from GitHub.
Each run uses its own containers, database, and network, removes them on
exit, and does not publish service ports on the host.

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --stack minimum
python3 ci/runtime.py ../wp-openfreemap.zip --stack current
```

`minimum` follows WordPress 7.1 / PHP 8.4; `current` follows WordPress
7.2 / PHP 8.6. Each run refreshes the selected image and prints the
resolved WordPress and PHP versions and the image digests. To rerun with
the exact same pair, copy a `docker.io/library/wordpress@sha256:…` reference
from the run log:

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --image "$WORDPRESS_IMAGE"
```

To run the shortcode integration check on either stack, use:

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --stack minimum --check shortcode
python3 ci/runtime.py ../wp-openfreemap.zip --stack current --check shortcode
```

The check installs and activates the supplied ZIP before verifying defaults,
custom attributes, invalid values, and distinct IDs for multiple maps.

Run WordPress Plugin Check on the extracted package with:

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --stack current --check plugin-check
```

The command runs the General category. Errors fail the check; warnings are
printed and do not fail it.

Run the Chromium smoke test on the current stack with:

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --stack current --check browser
```

The command pulls the Playwright image from Microsoft Container Registry and
the matching Playwright package from npm. Chromium runs in that container with
software rendering. The map uses a local style fixture; browser requests
outside the test site are blocked.

## Run the full CI suite locally

With the build and runtime prerequisites above, run:

```sh
python3 ci/suite.py ../wp-openfreemap.zip
```

This builds the ZIP once, verifies its contents, checks activation and
shortcodes on both stacks, then runs Plugin Check and Chromium on the
current stack. No GitHub credentials are required. To reproduce an
individual check, reuse the ZIP and use `--image` with a digest from the log:

```sh
python3 ci/runtime.py ../wp-openfreemap.zip --check shortcode --image "$WORDPRESS_IMAGE"
```

## Links
- https://openfreemap.org
- https://maplibre.org
