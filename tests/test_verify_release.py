import base64
import contextlib
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.request import Request
import zipfile

from scripts import verify_release as verifier


class ReleaseVerificationTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.tag = "v0.1.0"
        self.version = "0.1.0"
        self.wheel, self.sdist = verifier.asset_names(self.version)
        self.release = {
            "id": 10, "tag_name": self.tag, "draft": False,
            "assets": [
                {"name": name, "state": "uploaded", "id": index, "size": 4,
                 "digest": "sha256:" + hashlib.sha256(b"test").hexdigest()}
                for index, name in enumerate((self.wheel, self.sdist), 1)
            ],
        }
        self.github = Mock()
        self.github.tagged_version.return_value = self.version
        self.github.metadata.return_value = self.release
        self.github.get.return_value = b"test"

    def archives(self, wheel_version="0.1.0"):
        def metadata(version):
            return f"Name: task-tracker\nVersion: {version}\nRequires-Python: >=3.11\n".encode()

        with zipfile.ZipFile(self.root / self.wheel, "w") as archive:
            archive.writestr("task_tracker-0.1.0.dist-info/METADATA", metadata(wheel_version))
        with tarfile.open(self.root / self.sdist, "w:gz") as archive:
            data = metadata(self.version)
            member = tarfile.TarInfo("task_tracker-0.1.0/PKG-INFO")
            member.size = len(data)
            archive.addfile(member, io.BytesIO(data))

    def test_download_published_or_explicit_draft(self):
        for draft_id in (None, 10):
            self.release["draft"] = draft_id is not None
            target = self.root / str(draft_id)
            with contextlib.redirect_stdout(io.StringIO()):
                verifier.download(self.github, self.tag, draft_id, target)
            endpoint = "/releases/10" if draft_id else "/releases/tags/v0.1.0"
            self.github.metadata.assert_called_with(endpoint)
            self.assertEqual({p.name: p.read_bytes() for p in target.iterdir()},
                             {self.wheel: b"test", self.sdist: b"test"})

    def test_reject_wrong_draft_state_or_tag(self):
        for tag, draft_id in (("v0.2.0", None), (self.tag, 10)):
            with self.assertRaisesRegex(verifier.VerificationError, "tag or draft"):
                verifier.select_assets(self.release, tag, draft_id, self.version)

    def test_reject_missing_or_duplicate_asset(self):
        assets = self.release["assets"]
        for invalid in (assets[:1], [*assets, assets[0]]):
            self.release["assets"] = invalid
            with self.assertRaisesRegex(verifier.VerificationError, "exactly one uploaded"):
                verifier.select_assets(self.release, self.tag, None, self.version)

    def test_download_rejects_version_or_digest_mismatch(self):
        destination = self.root / "download"
        self.github.tagged_version.return_value = "0.2.0"
        with self.assertRaisesRegex(verifier.VerificationError, "version differs"):
            verifier.download(self.github, self.tag, None, destination)
        self.github.get.assert_not_called()
        self.github.tagged_version.return_value = self.version
        self.github.get.return_value = b"fake"
        with self.assertRaisesRegex(verifier.VerificationError, "SHA-256 mismatch"):
            verifier.download(self.github, self.tag, None, destination)
        self.assertFalse(destination.exists())

    def test_redirect_drops_credential_and_rejects_other_hosts(self):
        redirect = verifier.AssetRedirect()
        request = Request("https://api.github.com", headers={"Authorization": "Bearer synthetic"})
        url = "https://release-assets.githubusercontent.com/asset"
        redirected = redirect.redirect_request(request, None, 302, "", {}, url)
        self.assertIsNone(redirected.get_header("Authorization"))
        with self.assertRaises(verifier.VerificationError):
            redirect.redirect_request(request, None, 302, "", {}, "https://example.invalid/asset")

    def test_denied_git_hub_request_produces_safe_error(self):
        github = verifier.GitHub("owner/repo", "synthetic")
        with patch.object(github.opener, "open", side_effect=HTTPError(
            "https://api.github.com", 404, "synthetic", {}, None,
        )):
            with self.assertRaisesRegex(verifier.VerificationError, "HTTP 404"):
                github.get("/releases/10")

    def test_tagged_version_peels_tag_and_checks_main(self):
        github = verifier.GitHub("owner/repo", None)
        tag_sha, commit_sha = "a" * 40, "b" * 40
        responses = {
            "/git/ref/tags/v0.1.0": {
                "ref": "refs/tags/v0.1.0", "object": {"sha": tag_sha, "type": "tag"},
            },
            f"/git/tags/{tag_sha}": {"object": {"sha": commit_sha, "type": "commit"}},
            f"/compare/{commit_sha}...main": {"status": "ahead"},
            f"/contents/pyproject.toml?ref={commit_sha}": {
                "encoding": "base64",
                "content": base64.b64encode(b'[project]\nversion = "0.1.0"').decode(),
            },
        }
        with patch.object(github, "metadata", side_effect=responses.__getitem__):
            self.assertEqual(github.tagged_version(self.tag), self.version)
            responses[f"/compare/{commit_sha}...main"]["status"] = "diverged"
            with self.assertRaisesRegex(verifier.VerificationError, "outside main"):
                github.tagged_version(self.tag)

    def test_offline_install_uses_isolated_environment(self):
        with patch.dict(verifier.os.environ, {"GH_TOKEN": "synthetic", "PYTHONPATH": "synthetic"}):
            with patch.object(verifier.subprocess, "run") as run:
                verifier.installed_smoke(self.root / self.sdist, self.version, self.root, self.root)
        create, install, smoke = run.call_args_list
        self.assertIn("venv", create.args[0])
        self.assertIn("--no-index", install.args[0])
        self.assertIn("--no-deps", install.args[0])
        for call in (create, install, smoke):
            self.assertEqual(call.kwargs["cwd"], self.root)
            self.assertNotIn("GH_TOKEN", call.kwargs["env"])
            self.assertNotIn("PYTHONPATH", call.kwargs["env"])
        self.assertEqual(smoke.kwargs["env"]["TASK_TRACKER_EXPECTED_VERSION"], self.version)

    def test_metadata_failure_prevents_both_installs(self):
        self.archives(wheel_version="0.2.0")
        with patch.object(verifier, "installed_smoke") as smoke:
            with contextlib.redirect_stdout(io.StringIO()) as result:
                self.assertEqual(verifier.verify(self.tag, self.root, None), 1)
        smoke.assert_not_called()
        self.assertIn("installations skipped", result.getvalue())

    def test_artifacts_get_independent_results(self):
        self.archives()
        with patch.object(verifier, "installed_smoke", side_effect=[
            subprocess.CalledProcessError(1, ["pip"]), None,
        ]) as smoke:
            with contextlib.redirect_stdout(io.StringIO()) as result:
                self.assertEqual(verifier.verify(self.tag, self.root, None), 1)
        self.assertNotEqual(smoke.call_args_list[0].args[2], smoke.call_args_list[1].args[2])
        self.assertIn("FAIL verification: 1/2", result.getvalue())
