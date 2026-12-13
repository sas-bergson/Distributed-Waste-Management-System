"""Unit tests for the Feature 9 IMP implementation.

Module owner: LEKEANYI KERRING ATABONG (ICTU20241839), @lekeanyiKerring.
These tests exercise scan_policy with temporary files and synthetic reports.
Independent scanner integration and end-to-end tests belong to Feature 9 TEST.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scan_policy import languages, local_target, sarif_gate, zap_gate


class ScanPolicyTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)

    def write(self, name, value):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")
        return path

    def sarif(self, results, **extra):
        self.write(
            "analysis.sarif",
            {"version": "2.1.0", "runs": [{"results": results, **extra}]},
        )

    def test_language_discovery_excludes_dependencies(self):
        for name in ("services/a.py", "frontend/a.ts", "frontend/node_modules/b.js"):
            self.write(name, "source")
        self.assertEqual(languages(self.root), ["javascript-typescript", "python"])

    def test_empty_repository_has_no_languages(self):
        self.assertEqual(languages(self.root), [])

    def test_dependency_alone_is_not_source(self):
        self.write("services/.venv/a.py", "dependency")
        self.assertEqual(languages(self.root), [])

    def test_typescript_module_extensions_are_discovered(self):
        for suffix in (".mts", ".cts"):
            directory = self.root / suffix[1:]
            source = directory / "frontend" / ("main" + suffix)
            source.parent.mkdir(parents=True)
            source.write_text("export const value = 1;", encoding="utf-8")
            with self.subTest(suffix=suffix):
                self.assertEqual(languages(directory), ["javascript-typescript"])

    def test_repository_parent_name_does_not_hide_source(self):
        self.write("build/services/a.py", "source")
        self.assertEqual(languages(self.root / "build"), ["python"])

    def test_accept_loopback_origins(self):
        for target in ("http://127.0.0.1:8080", "http://localhost:3000/"):
            with self.subTest(target=target):
                self.assertEqual(local_target(target), target)

    def test_reject_remote_or_ambiguous_targets(self):
        for target in (
            "https://example.com",
            "http://localhost.example.com:80",
            "http://user:password@localhost:80",
            "http://localhost:80/private",
            "http://localhost:80?redirect=evil",
            "http://localhost:80#fragment",
            "http://localhost",
            "http://localhost:0",
            "http://localhost:99999",
            "http://localhost:80\\@example.com",
            "http://localhost:80\n",
            "http://169.254.169.254:80",
            "http://[::1]:8080",
        ):
            with self.subTest(target=target), self.assertRaises(ValueError):
                local_target(target)

    def test_clean_sarif_passes(self):
        self.sarif([])
        self.assertEqual(sarif_gate(self.root), 0)

    def test_sarif_findings_block(self):
        self.sarif([{"ruleId": "example"}])
        self.assertEqual(sarif_gate(self.root), 1)

    def test_missing_sarif_blocks(self):
        with self.assertRaises(ValueError):
            sarif_gate(self.root)

    def test_invalid_sarif_blocks(self):
        for document in (
            {},
            {"version": "2.1.0", "runs": []},
            {"version": "2.1.0", "runs": [{}]},
        ):
            self.write("analysis.sarif", document)
            with self.subTest(document=document), self.assertRaises(ValueError):
                sarif_gate(self.root)

    def test_failed_analysis_blocks(self):
        self.sarif([], invocations=[{"executionSuccessful": False}])
        with self.assertRaises(ValueError):
            sarif_gate(self.root)

    def test_sarif_error_notifications_block_successful_execution(self):
        for key in ("toolExecutionNotifications", "toolConfigurationNotifications"):
            self.sarif(
                [],
                invocations=[
                    {
                        "executionSuccessful": True,
                        key: [
                            {
                                "level": "error",
                                "message": {"text": "Analysis incomplete"},
                            }
                        ],
                    }
                ],
            )
            with self.subTest(key=key), self.assertRaises(ValueError):
                sarif_gate(self.root)

    def test_sarif_informational_notifications_pass(self):
        self.sarif(
            [],
            invocations=[
                {
                    "executionSuccessful": True,
                    "toolExecutionNotifications": [
                        {"level": "note"},
                        {"level": "none"},
                    ],
                }
            ],
        )
        self.assertEqual(sarif_gate(self.root), 0)

    def test_sarif_invalid_invocation_structure_blocks(self):
        for invocations in (
            {},
            [None],
            [{"executionSuccessful": "true"}],
            [{"executionSuccessful": True, "toolExecutionNotifications": {}}],
        ):
            self.sarif([], invocations=invocations)
            with self.subTest(invocations=invocations), self.assertRaises(ValueError):
                sarif_gate(self.root)

    def test_findings_in_any_sarif_report_block(self):
        self.sarif([])
        self.write(
            "second.sarif",
            {
                "version": "2.1.0",
                "runs": [{"results": [{"ruleId": "example"}]}],
            },
        )
        self.assertEqual(sarif_gate(self.root), 1)

    def test_zap_clean_report_passes(self):
        report = self.write("zap.json", {"site": [{"alerts": []}]})
        self.assertEqual(zap_gate(report, 0), 0)

    def test_all_nonzero_zap_outcomes_block(self):
        report = self.write("zap.json", {"site": [{"alerts": []}]})
        for code in (1, 2, 3):
            with self.subTest(code=code):
                self.assertEqual(zap_gate(report, code), 1)

    def test_zap_alert_blocks_even_if_exit_is_zero(self):
        report = self.write("zap.json", {"site": [{"alerts": [{"pluginid": "1"}]}]})
        self.assertEqual(zap_gate(report, 0), 1)

    def test_zap_empty_or_invalid_report_blocks(self):
        for document in ({}, {"site": []}, {"site": [{}]}):
            report = self.write("zap.json", document)
            with self.subTest(document=document), self.assertRaises(ValueError):
                zap_gate(report, 0)

    def test_zap_unknown_exit_blocks(self):
        report = self.write("zap.json", {"site": [{"alerts": []}]})
        with self.assertRaises(ValueError):
            zap_gate(report, 125)

    def test_cli_rejects_missing_and_broken_reports(self):
        script = Path(__file__).with_name("scan_policy.py")
        broken = self.root / "broken.json"
        broken.write_text("not JSON", encoding="utf-8")
        for arguments in (
            ["sarif", str(self.root)],
            ["zap", str(broken), "0"],
            ["target", "https://example.com"],
        ):
            with self.subTest(arguments=arguments):
                result = subprocess.run(
                    [sys.executable, str(script), *arguments],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("Security verification error", result.stderr)


if __name__ == "__main__":
    unittest.main()
