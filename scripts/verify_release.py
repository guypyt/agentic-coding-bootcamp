"""Download trusted Task Tracker distributions and verify their installations."""

import argparse
import base64
from email.parser import BytesParser
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import tomllib
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile
import zlib

SMOKE = Path(__file__).resolve().parents[1] / "tests" / "installation_smoke.py"


class VerificationError(Exception):
    pass


def release_version(tag):
    if not re.fullmatch(r"v(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag):
        raise VerificationError("Expected a tag of the form vMAJOR.MINOR.PATCH")
    return tag[1:]


def asset_names(version):
    stem = f"task_tracker-{version}"
    return f"{stem}-py3-none-any.whl", f"{stem}.tar.gz"


class AssetRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        destination = urlsplit(newurl)
        if destination.scheme != "https" or destination.hostname not in {
            "release-assets.githubusercontent.com", "objects.githubusercontent.com",
        } or destination.username is not None or destination.port not in (None, 443):
            raise VerificationError("Unexpected GitHub asset redirect")
        # Redirect targets have their own signed URL. Never forward credentials.
        return Request(newurl, headers={"Accept": "application/octet-stream"})


class GitHub:
    def __init__(self, repo, token):
        if not re.fullmatch(r"[A-Za-z0-9_-]+/[A-Za-z0-9_.-]+", repo) or repo.split("/")[1] in {".", ".."}:
            raise VerificationError("Expected a GitHub repository in OWNER/REPO format")
        self.base = f"https://api.github.com/repos/{repo}"
        self.token = token
        self.opener = build_opener(AssetRedirect())

    def get(self, path, accept="application/vnd.github+json", limit=8 * 1024 * 1024):
        headers = {"Accept": accept, "X-GitHub-Api-Version": "2022-11-28"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        try:
            with self.opener.open(Request(self.base + path, headers=headers), timeout=30) as response:
                data = response.read(limit + 1)
        except HTTPError as error:
            raise VerificationError(
                f"GitHub returned HTTP {error.code}. Check release visibility and read access."
            ) from None
        except (URLError, OSError):
            raise VerificationError("GitHub request failed or timed out") from None
        if len(data) > limit:
            raise VerificationError("GitHub response exceeded its size limit")
        return data

    def metadata(self, path):
        return json.loads(self.get(path))

    def tagged_version(self, tag):
        ref = self.metadata(f"/git/ref/tags/{tag}")
        if ref["ref"] != f"refs/tags/{tag}":
            raise VerificationError("GitHub returned a different tag")
        target = ref["object"]
        for _ in range(5):
            sha = target["sha"]
            if not re.fullmatch(r"[a-f0-9]{40}", sha):
                raise VerificationError("Invalid Git object ID")
            if target["type"] == "commit":
                break
            if target["type"] != "tag":
                raise VerificationError("Release tag does not identify a commit")
            target = self.metadata(f"/git/tags/{sha}")["object"]
        else:
            raise VerificationError("Could not resolve release tag to a commit")
        comparison = self.metadata(f"/compare/{sha}...main")
        if comparison["status"] not in ("ahead", "identical"):
            raise VerificationError("Release tag is outside main history")
        source = self.metadata(f"/contents/pyproject.toml?ref={sha}")
        if source["encoding"] != "base64":
            raise VerificationError("Unexpected tagged pyproject encoding")
        project = tomllib.loads(base64.b64decode(source["content"]).decode("utf-8"))
        return project["project"]["version"]


def select_assets(release, tag, draft_id, version):
    if release["tag_name"] != tag or release["draft"] is not (draft_id is not None):
        raise VerificationError("Release tag or draft status does not match the request")
    if draft_id is not None and release["id"] != draft_id:
        raise VerificationError("GitHub returned a different draft ID")
    selected = []
    for name in asset_names(version):
        matches = [asset for asset in release["assets"] if asset["name"] == name]
        if len(matches) != 1 or matches[0]["state"] != "uploaded":
            raise VerificationError(f"Expected exactly one uploaded {name}")
        selected.append(matches[0])
    return selected


def download(github, tag, draft_id, output):
    version = release_version(tag)
    if github.tagged_version(tag) != version:
        raise VerificationError("Tagged package version differs from the release tag")
    endpoint = f"/releases/{draft_id}" if draft_id is not None else f"/releases/tags/{tag}"
    assets = select_assets(github.metadata(endpoint), tag, draft_id, version)
    if output.exists():
        raise VerificationError("Download destination must not already exist")
    downloads = []
    for name, asset in zip(asset_names(version), assets):
        asset_id, size = asset["id"], asset["size"]
        if type(asset_id) is not int or asset_id < 1 or type(size) is not int or not 0 < size <= 32 * 1024 * 1024:
            raise VerificationError(f"Invalid asset ID or size for {name}")
        data = github.get(f"/releases/assets/{asset_id}", "application/octet-stream", limit=size)
        if len(data) != size:
            raise VerificationError(f"Size mismatch for {name}")
        digest = asset.get("digest")
        if digest and digest != f"sha256:{hashlib.sha256(data).hexdigest()}":
            raise VerificationError(f"SHA-256 mismatch for {name}")
        if not digest:
            print(f"NOTE {name}: GitHub did not provide a digest")
        downloads.append((name, data))
    output.mkdir()
    for name, data in downloads:
        with (output / name).open("xb") as file:
            file.write(data)
    print(f"PASS download {tag}: wheel and sdist")


def check_metadata(path, version):
    limit = 64 * 1024
    if path.suffix == ".whl":
        expected = f"task_tracker-{version}.dist-info/METADATA"
        with zipfile.ZipFile(path) as archive:
            matches = [item for item in archive.infolist() if item.filename == expected]
            if len(matches) != 1 or matches[0].file_size > limit:
                raise VerificationError("Missing, duplicate, or oversized wheel metadata")
            with archive.open(matches[0]) as file:
                data = file.read(limit + 1)
    else:
        expected = f"task_tracker-{version}/PKG-INFO"
        with tarfile.open(path, "r:gz") as archive:
            matches = [item for item in archive if item.name == expected]
            if len(matches) != 1 or not matches[0].isfile() or matches[0].size > limit:
                raise VerificationError("Missing, duplicate, or invalid sdist metadata")
            with archive.extractfile(matches[0]) as file:
                data = file.read(limit + 1)
    metadata = BytesParser().parsebytes(data)
    if len(data) > limit or any(metadata.get_all(key) != [value] for key, value in (
        ("Name", "task-tracker"), ("Version", version), ("Requires-Python", ">=3.11"),
    )) or metadata.get_all("Requires-Dist"):
        raise VerificationError("Distribution metadata does not match the expected package")


def installed_smoke(artifact, version, work, wheelhouse):
    home = work / "home"
    home.mkdir()
    env = {key: os.environ[key] for key in (
        "PATH", "SYSTEMROOT", "WINDIR", "LANG", "LC_ALL",
    ) if key in os.environ}
    env.update(HOME=str(home), USERPROFILE=str(home), TMPDIR=str(work), TEMP=str(work),
               TMP=str(work), PIP_CONFIG_FILE=os.devnull, PIP_DISABLE_PIP_VERSION_CHECK="1",
               PIP_NO_INPUT="1")
    venv = work / "venv"
    subprocess.run([sys.executable, "-I", "-m", "venv", str(venv)],
                   cwd=work, env=env, check=True, timeout=120)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    options = ["--no-deps"]
    if artifact.suffix == ".whl":
        options.append("--no-index")
    elif wheelhouse is not None:
        options.extend(["--no-index", "--find-links", str(wheelhouse)])
        env.update(PIP_NO_INDEX="1", PIP_FIND_LINKS=str(wheelhouse))
    else:
        options.extend(["--index-url", "https://pypi.org/simple"])
    subprocess.run([str(python), "-I", "-m", "pip", "install", *options, str(artifact)],
                   cwd=work, env=env, check=True, timeout=300)
    env.update(TASK_TRACKER_WHEEL="1", TASK_TRACKER_EXPECTED_VERSION=version)
    subprocess.run([str(python), "-I", str(SMOKE)], cwd=work, env=env, check=True, timeout=120)


def verify(tag, assets_dir, wheelhouse):
    version = release_version(tag)
    artifacts = [assets_dir.resolve() / name for name in asset_names(version)]
    offline = wheelhouse.resolve(strict=True) if wheelhouse is not None else None
    if offline is not None and not offline.is_dir():
        raise VerificationError("Wheelhouse must be a directory")
    valid = True
    for artifact in artifacts:
        try:
            check_metadata(artifact, version)
        except (
            VerificationError, OSError, zipfile.BadZipFile, tarfile.TarError,
            EOFError, RuntimeError, zlib.error,
        ) as error:
            reason = str(error) if isinstance(error, VerificationError) else "Unable to read archive"
            print(f"FAIL {artifact.name}: {reason}")
            valid = False
    if not valid:
        print("FAIL verification: installations skipped because archive validation failed")
        return 1

    results = []
    for artifact in artifacts:
        try:
            with tempfile.TemporaryDirectory(prefix="task-tracker-release-") as directory:
                installed_smoke(artifact, version, Path(directory), offline)
        except (OSError, subprocess.SubprocessError):
            print(f"FAIL {artifact.name}: isolated installation or CLI smoke test failed")
            results.append(False)
        else:
            print(f"PASS {artifact.name}: isolated installation and CLI smoke tests")
            results.append(True)
    passed = sum(results)
    print(f"{'PASS' if all(results) else 'FAIL'} verification: {passed}/{len(results)} distributions passed")
    return 0 if all(results) else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("download")
    fetch.add_argument("--tag", required=True)
    fetch.add_argument("--repo", required=True)
    fetch.add_argument("--draft-id", type=int)
    fetch.add_argument("--output-dir", type=Path, required=True)
    check = commands.add_parser("verify")
    check.add_argument("--tag", required=True)
    check.add_argument("--assets-dir", type=Path, required=True)
    check.add_argument("--wheelhouse", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "verify":
            return verify(args.tag, args.assets_dir, args.wheelhouse)
        if args.draft_id is not None and args.draft_id < 1:
            raise VerificationError("Draft ID must be positive")
        download(GitHub(args.repo, os.getenv("GH_TOKEN")), args.tag, args.draft_id, args.output_dir)
    except VerificationError as error:
        print(f"FAIL {args.command}: {error}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print(f"FAIL {args.command}: invalid response or inaccessible local files", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
