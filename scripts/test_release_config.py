from __future__ import annotations

import base64
import json
import re
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from generate_sparkle_appcast import SPARKLE_NS, build_feed, load_metadata

ROOT = Path(__file__).resolve().parents[1]


def metadata(architecture: str, asset_name: str | None = None) -> dict[str, object]:
    return {
        "architecture": architecture,
        "asset_name": asset_name or f"RealmsLauncher-macOS-{architecture}.zip",
        "asset_size": 1024,
        "signature": base64.b64encode(bytes(64)).decode("ascii"),
        "bundle_version": "11.0.4",
        "short_version": "11.0.4",
        "minimum_system_version": "12.0",
    }


class SparkleAppcastTests(unittest.TestCase):
    def test_generates_architecture_specific_release_feed(self) -> None:
        item = metadata("arm64")
        feed = build_feed("arm64", item, "RealmsLauncher/RealmsLauncher", "11.0.4")
        enclosure = feed.find(".//enclosure")
        self.assertIsNotNone(enclosure)
        assert enclosure is not None
        self.assertIn("/releases/download/11.0.4/", enclosure.attrib["url"])
        self.assertEqual(feed.findtext(f".//{{{SPARKLE_NS}}}version"), "11.0.4")
        self.assertEqual(feed.findtext(f".//{{{SPARKLE_NS}}}shortVersionString"), "11.0.4")
        self.assertEqual(enclosure.attrib[f"{{{SPARKLE_NS}}}edSignature"], item["signature"])
        self.assertEqual(feed.findtext(f".//{{{SPARKLE_NS}}}minimumSystemVersion"), "12.0")

    def test_requires_both_architectures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "arm64" / "sparkle-update.json").parent.mkdir(parents=True)
            arm_dir = root / "arm64"
            (arm_dir / "sparkle-update.json").write_text(json.dumps(metadata("arm64")), encoding="utf-8")
            (arm_dir / "RealmsLauncher-macOS-arm64.zip").write_bytes(bytes(1024))
            with self.assertRaisesRegex(ValueError, "missing Sparkle metadata"):
                load_metadata(root)

    def test_rejects_duplicate_architecture_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "arm-a").mkdir()
            (root / "arm-b").mkdir()
            (root / "intel").mkdir()
            (root / "arm-a" / "sparkle-update.json").write_text(json.dumps(metadata("arm64")), encoding="utf-8")
            (root / "arm-b" / "sparkle-update.json").write_text(json.dumps(metadata("arm64")), encoding="utf-8")
            (root / "intel" / "sparkle-update.json").write_text(json.dumps(metadata("x86_64")), encoding="utf-8")
            (root / "arm-a" / "RealmsLauncher-macOS-arm64.zip").write_bytes(bytes(1024))
            (root / "intel" / "RealmsLauncher-macOS-x86_64.zip").write_bytes(bytes(1024))
            with self.assertRaisesRegex(ValueError, "duplicate Sparkle metadata"):
                load_metadata(root)

    def test_rejects_missing_release_archive(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "arm").mkdir()
            (root / "intel").mkdir()
            (root / "arm" / "sparkle-update.json").write_text(json.dumps(metadata("arm64")), encoding="utf-8")
            (root / "intel" / "sparkle-update.json").write_text(json.dumps(metadata("x86_64")), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exactly one downloaded asset"):
                load_metadata(root)

    def test_rejects_archive_size_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for arch in ("arm64", "x86_64"):
                directory = root / arch
                directory.mkdir()
                item = metadata(arch)
                (directory / str(item["asset_name"])).write_bytes(b"short")
                (directory / "sparkle-update.json").write_text(json.dumps(item), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "asset_size does not match"):
                load_metadata(root)

    def test_rejects_invalid_ed25519_signature_length(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "arm").mkdir()
            (root / "intel").mkdir()
            invalid = metadata("arm64")
            invalid["signature"] = "AAAA"
            (root / "arm" / "sparkle-update.json").write_text(json.dumps(invalid), encoding="utf-8")
            (root / "intel" / "sparkle-update.json").write_text(json.dumps(metadata("x86_64")), encoding="utf-8")
            (root / "arm" / "RealmsLauncher-macOS-arm64.zip").write_bytes(bytes(1024))
            (root / "intel" / "RealmsLauncher-macOS-x86_64.zip").write_bytes(bytes(1024))
            with self.assertRaisesRegex(ValueError, "64 bytes"):
                load_metadata(root)

    def test_rejects_asset_path_traversal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "arm").mkdir()
            (root / "intel").mkdir()
            (root / "arm" / "sparkle-update.json").write_text(json.dumps(metadata("arm64", "../payload.zip")), encoding="utf-8")
            (root / "intel" / "sparkle-update.json").write_text(json.dumps(metadata("x86_64")), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "basename"):
                load_metadata(root)

    def test_updater_architecture_pattern_covers_real_asset_names(self) -> None:
        source = (ROOT / "launcher/updater/prismupdater/PrismUpdater.cpp").read_text(encoding="utf-8")
        line = next(line for line in source.splitlines() if "armAssetPattern" in line)
        pattern = line.split('R"(', 1)[1].rsplit(')"', 1)[0]
        matcher = re.compile(pattern)
        self.assertIsNotNone(matcher.search("realmslauncher-linux-aarch64.appimage"))
        self.assertIsNotNone(matcher.search("realmslauncher-windows-arm-gnu-setup.exe"))
        self.assertIsNone(matcher.search("realmslauncher-windows-setup.exe"))
        self.assertIsNone(matcher.search("realmslauncher-linux-x86_64.appimage"))

    def test_updater_filters_windows_toolchain_mismatches(self) -> None:
        source = (ROOT / "launcher/updater/prismupdater/PrismUpdater.cpp").read_text(encoding="utf-8")
        self.assertIn("platform_is_gnu == asset_is_gnu", source)

        def matches(platform: str, asset: str) -> bool:
            platform = platform.lower()
            asset = asset.lower()
            return platform in asset and (("-gnu" in platform) == ("-gnu" in asset))

        self.assertTrue(matches("windows", "RealmsLauncher-Windows-Setup.exe"))
        self.assertFalse(matches("windows", "RealmsLauncher-Windows-GNU-Setup.exe"))
        self.assertTrue(matches("windows-gnu", "RealmsLauncher-Windows-GNU-Setup.exe"))
        self.assertFalse(matches("windows-gnu", "RealmsLauncher-Windows-Setup.exe"))
        self.assertTrue(matches("windows-arm", "RealmsLauncher-Windows-ARM-Setup.exe"))
        self.assertFalse(matches("windows-arm", "RealmsLauncher-Windows-ARM-GNU-Setup.exe"))
        self.assertTrue(matches("windows-arm-gnu", "RealmsLauncher-Windows-ARM-GNU-Setup.exe"))

    def test_update_source_is_realmslauncher(self) -> None:
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        self.assertIn('set(Launcher_UPDATER_GITHUB_REPO "https://github.com/RealmsLauncher/RealmsLauncher"', cmake)
        self.assertNotIn("Diegiwg/PrismLauncher-Cracked", cmake)

    def test_macos_updates_use_realmslauncher_signed_appcasts(self) -> None:
        cmake = (ROOT / "CMakeLists.txt").read_text(encoding="utf-8")
        section = cmake.split("set(MACOSX_SPARKLE_UPDATE_PUBLIC_KEY", 1)[1].split("endif()", 1)[0]
        self.assertIn("github.com/RealmsLauncher/RealmsLauncher/releases/latest/download/appcast-macos-", section)
        self.assertNotIn("prismlauncher.org/feed/appcast.xml", section)
        self.assertIn("set(MACOSX_BUNDLE_BUNDLE_VERSION", cmake)

    def test_release_workflow_uses_reusable_build_and_waits_for_success(self) -> None:
        build = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("  workflow_call:", build)
        self.assertIn("inputs.create-release == true && (github.event_name != 'workflow_dispatch' || github.ref == 'refs/heads/main')", build)
        self.assertNotIn("always() && inputs.create-release", build)
        self.assertIn("uses: ./.github/workflows/build.yml", release)
        self.assertIn("create-release: true", release)

    def test_release_creation_is_limited_to_main_or_version_tags(self) -> None:
        build = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        release = (ROOT / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertIn("github.event_name != 'workflow_dispatch' || github.ref == 'refs/heads/main'", build)
        self.assertIn("Releases may only be created from main or a version tag.", build)
        self.assertIn("github.event_name == 'push' || github.ref == 'refs/heads/main'", release)
        self.assertIn('"[0-9]+.[0-9]+.[0-9]+"', release)

    def test_release_workflow_keeps_tag_and_asset_steps_separate(self) -> None:
        build = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("- name: Show Assets", build)
        self.assertIn("- name: Create or verify release tag", build)
        self.assertIn("- name: Upload Assets", build)
        self.assertIn("- name: Generate macOS Sparkle appcasts", build)
        self.assertIn("- name: Publish completed release", build)
        asset_block = build.split("- name: Upload Assets", 1)[1].split("- name: Generate macOS Sparkle appcasts", 1)[0]
        self.assertIn("set -euo pipefail", asset_block)
        lines = asset_block.splitlines()
        find_index = next(i for i, line in enumerate(lines) if "find artifacts -type f" in line)
        self.assertTrue(lines[find_index].rstrip().endswith(chr(92)))
        self.assertTrue(lines[find_index + 1].lstrip().startswith("-name"))
        self.assertIn('for file in "'+chr(36)+'{assets[@]}"', asset_block)

    def test_linux_build_uses_ccache(self) -> None:
        build = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("Setup ccache", build)
        self.assertIn("variant: ccache", build)
        self.assertIn("CMAKE_C_COMPILER_LAUNCHER=ccache", build)
        self.assertIn("CMAKE_CXX_COMPILER_LAUNCHER=ccache", build)
        self.assertIn("Show compiler cache statistics", build)

    def test_release_requires_a_sparkle_signing_secret(self) -> None:
        build = (ROOT / ".github/workflows/build.yml").read_text(encoding="utf-8")
        self.assertIn("SPARKLE_ED25519_KEY", build)
        self.assertIn("SPARKLE_ED25519_KEY is required for signed macOS releases.", build)

    def test_winget_requires_token_when_package_is_configured(self) -> None:
        publish = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
        self.assertIn("WINGET_PACKAGE_ID", publish)
        self.assertIn("WINGET_TOKEN is required", publish)

    def test_winget_does_not_target_prism_package(self) -> None:
        publish = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
        self.assertNotIn("PrismLauncher.PrismLauncher", publish)
        self.assertIn("vars.WINGET_PACKAGE_ID", publish)


if __name__ == "__main__":
    unittest.main()
