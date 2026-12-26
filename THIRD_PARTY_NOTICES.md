# Third-party notices

Original project code and the synthetic extension are MIT licensed. The
supervisor and tests use the Python standard library. No third-party
application library was added. The only adapted third-party file in Git
is the seccomp configuration. System programs run separately and retain
their own terms. No GPL or AGPL implementation is copied into this repository.

## Seccomp policy

[runtime/chromium-seccomp.json](runtime/chromium-seccomp.json) is a
**modified** copy of [Moby profiles, commit 8c7b0d245fcc96dcb12ded02e1c2a976933cda90](https://github.com/moby/profiles/blob/8c7b0d245fcc96dcb12ded02e1c2a976933cda90/seccomp/default.json),
licensed under [Apache-2.0](runtime/LICENSE.moby). Agent Browser contributors
changed both clone masks and added chroot and user-only unshare rules.
See [SECURITY.md](SECURITY.md). Preserve this attribution, modification
notice, upstream notices and the Apache license in redistributions.

## Components reviewed for local deployment

The Dockerfile pins the [Debian official image](https://hub.docker.com/_/debian)
`trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979`.
Debian is an aggregation with per-package licenses. Signed trixie and
trixie-security repositories supply updates at build time. The versions
below describe the amd64 test build. Rebuilds can differ.

| Component and Debian source | Test version | Terms and obligations |
| --- | --- | --- |
| [Chromium and chromium-common](https://tracker.debian.org/pkg/chromium) | 156.0.8078.159-1~deb13u1 | BSD-3-Clause core. Keep copyright, conditions and disclaimer, respect non-endorsement. Include Chromium credits and separately review bundled codecs, fonts, libraries and Debian launcher (GPL-2.0-or-later). Retain third-party notices and meet applicable copyleft source obligations. |
| [TigerVNC standalone server and common](https://tracker.debian.org/pkg/tigervnc) | 1.15.0+dfsg-2.1~deb13u1 | GPL-2.0-or-later with X11, BSD and other portions. Preserve licenses and disclaimers and supply corresponding source on binary redistribution. |
| [Openbox](https://tracker.debian.org/pkg/openbox) | 3.6.1-12+b2 | GPL-2.0-or-later. Preserve license and copyright and supply corresponding source on redistribution. |
| [x11-utils](https://tracker.debian.org/pkg/x11-utils) | 7.7+7 | Per-tool X11/MIT-style terms for xdpyinfo and xwininfo. Preserve permission, copyright and warranty notices. |
| [Liberation fonts](https://tracker.debian.org/pkg/fonts-liberation) | 1:2.1.5-3 | SIL OFL 1.1. Retain copyright and license, respect reserved names and no standalone sale. Debian packaging has separate terms. |
| [noVNC](https://tracker.debian.org/pkg/novnc) | 1:1.6.0-2 | MPL-2.0 JavaScript, BSD-2-Clause HTML/CSS and DES, MIT and zlib portions, OFL font, CC BY-SA 3.0 icons. Serve unmodified package files with attribution, licensing and source access. Keep MPL-covered file changes under MPL and share icon adaptations alike. |
| [websockify and python3-websockify](https://tracker.debian.org/pkg/websockify) | 0.12.0+dfsg1-4+b1 | LGPL-3.0 primary code, other file and packaging licenses. Standalone executable. Preserve licenses, supply corresponding source for redistributed covered components and allow user replacement and debugging of modifications. |
| [nginx](https://tracker.debian.org/pkg/nginx) | 1.26.3-3+deb13u12 | BSD-2-Clause core. Preserve copyright, conditions and disclaimer. Packaging and contributed tools have separate terms. |
| [Apache htpasswd in apache2-utils](https://tracker.debian.org/pkg/apache2) | 2.4.72-1~deb13u1 | Apache-2.0. Keep license, attribution and applicable NOTICE, identify changes. |
| [Python 3.13](https://tracker.debian.org/pkg/python3.13) | 3.13.5-2+deb13u5 | PSF license and component terms. Retain Python license history, notices and disclaimers, describe modifications. |
| [CA certificates](https://tracker.debian.org/pkg/ca-certificates) | 20250419+deb13u1 | Mozilla trust material under MPL-2.0, Debian scripts under GPL-2.0-or-later. Keep notices and provide corresponding source for covered files. |

[Package inventory](docs/runtime-packages.tsv) records binary and source
versions from dpkg-query for both images. The final column lists short
License headers extracted from Debian copyright files. These include
packaging and optional source files, omit free-form terms and are not
SPDX conclusions. Consult `/usr/share/doc/<package>/copyright`,
`/usr/share/common-licenses`, `chrome://credits` and the exact source
package from [Debian](https://deb.debian.org/debian/) or its
[archive](https://snapshot.debian.org/). For example, the viewer serves
noVNC source assets directly and exposes its Debian attribution at
`/notices.txt` behind the same authentication. See the
[MPL 2.0 license](https://www.mozilla.org/MPL/2.0/).

## Distribution boundary

This review covers local execution of the listed programs. The repository
ships build instructions. Do not publish images based on this review.
Before any redistribution, compare the actual package set, preserve notices,
provide the applicable license texts, obtain matching complete corresponding
sources including patches and build instructions, and review LGPL relinking,
installation information, multimedia patents and trademark requirements.
The inventory is not a legal clearance for all transitive components.
Docker Engine, Compose, Docker's injected init, SSH, Git and test tools are
host-provided and are not distributed by the project.
