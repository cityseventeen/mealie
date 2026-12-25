# ruff: noqa: T201
"""Build the fork's Docker image from the last commit, with Mealie's own Dockerfile.

Usage: python fork/build_image.py [--tag ricettario:locale] [--ca certificate.pem]

Some antivirus programs and company proxies replace the certificates of HTTPS sites. Windows trusts them, but the
build containers don't, so downloads fail with an "unknown issuer" error. `--ca` adds that certificate to the two
base images. The checks stay on, and the Dockerfile is not changed.
"""

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BASE_IMAGE = re.compile(r"^FROM ((node|python):\S+)", re.MULTILINE)
CA_PATH = "/usr/local/share/ca-certificates/extra.crt"
BUNDLE = "/etc/ssl/certs/ca-certificates.crt"

TRUST = {
    "node": f"ENV NODE_EXTRA_CA_CERTS={CA_PATH}",
    "python": (
        "RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && update-ca-certificates\n"
        f"ENV SSL_CERT_FILE={BUNDLE} PIP_CERT={BUNDLE} REQUESTS_CA_BUNDLE={BUNDLE}"
    ),
}


def run(*command: str) -> None:
    subprocess.run(command, cwd=REPO, check=True)


def trusted_base_images(ca: Path, folder: Path) -> list[str]:
    """Copies of the base images that trust `ca`, as options that make the build use them instead"""
    (folder / "extra.crt").write_bytes(ca.read_bytes())
    options = []
    for image, kind in BASE_IMAGE.findall((REPO / "docker" / "Dockerfile").read_text(encoding="utf-8")):
        tag = f"ricettario-base-{kind}"
        dockerfile = folder / f"{kind}.Dockerfile"
        dockerfile.write_text(f"FROM {image}\nCOPY extra.crt {CA_PATH}\n{TRUST[kind]}\n", encoding="utf-8")
        run("docker", "build", "--quiet", "--tag", tag, "--file", str(dockerfile), str(folder))
        options += ["--build-context", f"{image}=docker-image://{tag}"]
    return options


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tag", default="ricettario:locale")
    parser.add_argument("--ca", type=Path, help="certificate to trust during the build, in PEM format")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory() as temp:
        options = trusted_base_images(args.ca, Path(temp)) if args.ca else []
        build = ["docker", "buildx", "build", "--load", "--target", "production", "--tag", args.tag, *options]
        # The source comes from git, not from the working tree: on Windows, files there can have other line endings
        with subprocess.Popen(["git", "archive", "--format=tar", "HEAD"], cwd=REPO, stdout=subprocess.PIPE) as source:
            subprocess.run([*build, "--file", "docker/Dockerfile", "-"], stdin=source.stdout, check=True)
    print(f"Built {args.tag}")


if __name__ == "__main__":
    main()
