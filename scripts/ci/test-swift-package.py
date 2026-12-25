#!/usr/bin/env python3
"""Focused command-contract and real-fixture tests for swift-package.sh."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/ci/swift-package.sh"
FIXTURE = ROOT / "scripts/ci/fixtures/swift-package"


def enumeration(*targets):
    return {
        "errors": [],
        "values": [{
            "kind": "plan",
            "name": "Fixture-Package",
            "children": [{
                "kind": "target",
                "name": target,
                "children": [{
                    "kind": "class",
                    "name": target,
                    "children": [{"kind": "test", "name": "testExecutes()"}],
                }],
            } for target in targets],
        }],
    }


class SchemeSelectionTests(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory(prefix="swift-package-test-")
        self.root = Path(self.scratch.name)
        (self.root / "Package.swift").write_text("// fixture\n", encoding="utf-8")
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "xcodebuild.log"
        self.swift_log = self.root / "swift.log"
        self._write_stub("swift", """
            #!/usr/bin/env python3
            import json
            import os
            from pathlib import Path
            import sys
            with Path(os.environ["P190_SWIFT_LOG"]).open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(sys.argv[1:]) + "\\n")
            print(os.environ["P190_PACKAGE_JSON"])
        """)
        self._write_stub("xcrun", """
            #!/usr/bin/env python3
            import json
            import os
            from pathlib import Path
            import sys
            if "xcresulttool" in sys.argv:
                result = Path(sys.argv[sys.argv.index("--path") + 1])
                if (result / "fail-extraction").exists():
                    raise SystemExit(1)
                print((result / "tests.json").read_text())
                raise SystemExit(0)
            print(os.environ.get("P190_DEVICES_JSON", json.dumps({"devices": {
                "com.apple.CoreSimulator.SimRuntime.iOS-18-0": [{
                    "name": "iPhone 16", "udid": "FIXTURE-DEVICE"
                }]
            }})))
        """)
        self._write_stub("xcodebuild", """
            #!/usr/bin/env python3
            import json
            import os
            from pathlib import Path
            import sys

            arguments = sys.argv[1:]
            with Path(os.environ["P190_LOG"]).open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(arguments) + "\\n")
            if "-list" in arguments:
                print(os.environ["P190_SCHEMES_JSON"])
                raise SystemExit(0)
            scheme = arguments[arguments.index("-scheme") + 1]
            if "-enumerate-tests" in arguments:
                spec = json.loads(os.environ["P190_ENUMERATIONS"])[scheme]
                if "result" in spec or "result_raw" in spec:
                    result = Path(arguments[arguments.index(
                        "-resultBundlePath") + 1])
                    result.mkdir()
                    content = spec.get("result_raw",
                                       json.dumps(spec.get("result")))
                    (result / "tests.json").write_text(
                        content, encoding="utf-8")
                    if spec.get("extraction_exit"):
                        (result / "fail-extraction").touch()
                if spec.get("exit"):
                    raise SystemExit(spec["exit"])
                if "raw" in spec:
                    content = spec["raw"]
                elif "output" in spec:
                    content = json.dumps(spec["output"])
                else:
                    raise SystemExit(0)
                output = Path(arguments[arguments.index(
                    "-test-enumeration-output-path") + 1])
                output.write_text(content, encoding="utf-8")
                raise SystemExit(0)
            print(f"executed {scheme}")
            final_exit = int(os.environ.get("P190_FINAL_TEST_EXIT", "0"))
            raise SystemExit(final_exit)
        """)

    def tearDown(self):
        self.scratch.cleanup()

    def _write_stub(self, name, content):
        path = self.bin / name
        path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")
        path.chmod(0o755)

    def run_helper(self, schemes_json, enumerations, targets=None, simulator_id=None,
                   devices=None, runner_temp=None, heavy_lock_held="1",
                   path_override=None, final_test_exit=None):
        package = {
            "targets": targets or [
                {"name": "StrataTests", "type": "test"},
                {"name": "DesignTokensTests", "type": "test"},
            ],
        }
        environment = os.environ.copy()
        path_value = (
            path_override
            if path_override is not None
            else f"{self.bin}{os.pathsep}{environment['PATH']}"
        )
        environment.update({
            "PATH": path_value,
            "P190_ENUMERATIONS": json.dumps(enumerations),
            "P190_LOG": str(self.log),
            "P190_SWIFT_LOG": str(self.swift_log),
            "P190_PACKAGE_JSON": json.dumps(package),
            "P190_SCHEMES_JSON": schemes_json,
            "SWIFT_PACKAGE_ROOT": str(self.root),
        })
        environment.pop("SWIFT_PACKAGE_SIMULATOR_ID", None)
        environment.pop("SDS_CI_HEAVY_LOCK_HELD", None)
        environment.pop("P190_FINAL_TEST_EXIT", None)
        if heavy_lock_held is not None:
            environment["SDS_CI_HEAVY_LOCK_HELD"] = heavy_lock_held
        if final_test_exit is not None:
            environment["P190_FINAL_TEST_EXIT"] = str(final_test_exit)
        if simulator_id is not None:
            environment["SWIFT_PACKAGE_SIMULATOR_ID"] = simulator_id
        if devices is not None:
            environment["P190_DEVICES_JSON"] = json.dumps({"devices": devices})
        if runner_temp is not None:
            environment["RUNNER_TEMP"] = str(runner_temp)
        return subprocess.run(
            [HELPER, "ios"],
            text=True,
            capture_output=True,
            env=environment,
        )

    def invocations(self):
        if not self.log.exists():
            return []
        return [
            json.loads(line)
            for line in self.log.read_text(encoding="utf-8").splitlines()
        ]

    def assert_no_final_test(self):
        final_tests = [
            command for command in self.invocations()
            if "test" in command and "-enumerate-tests" not in command
        ]
        self.assertEqual(final_tests, [])

    def test_scheme_order_does_not_change_complete_selection(self):
        cases = [
            ["Product", "Complete", "Incomplete"],
            ["Incomplete", "Complete", "Product"],
        ]
        for schemes in cases:
            with self.subTest(schemes=schemes):
                self.log.unlink(missing_ok=True)
                result = self.run_helper(
                    json.dumps({"workspace": {"name": "Fixture",
                                              "schemes": schemes}}),
                    {
                        "Product": {},
                        "Complete": {"output": enumeration(
                            "DesignTokensTests", "StrataTests")},
                        "Incomplete": {"output": enumeration(
                            "StrataTests")},
                    },
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                final = [
                    command for command in self.invocations()
                    if "test" in command and "-enumerate-tests" not in command
                ]
                self.assertEqual(len(final), 1)
                self.assertEqual(final[0][final[0].index("-scheme") + 1],
                                 "Complete")
                self.assertNotIn("-only-testing", final[0])
                self.assertNotIn("-skip-testing", final[0])

    def test_disables_diagnostic_collection_for_all_test_actions(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
            {"Complete": {"output": enumeration(
                "DesignTokensTests", "StrataTests")}},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        test_actions = [command for command in self.invocations() if "test" in command]
        self.assertEqual(len(test_actions), 2)
        for command in test_actions:
            self.assertIn("-collect-test-diagnostics", command)
            self.assertEqual(command[command.index("-collect-test-diagnostics") + 1],
                             "never")
            self.assertIn("-derivedDataPath", command)
            self.assertNotIn("-only-testing", command)
            self.assertNotIn("-skip-testing", command)

    def test_bounds_derived_data_under_runner_temp_and_cleans_up(self):
        runner_temp = self.root / "runner-temp"
        runner_temp.mkdir()
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Incomplete", "Complete"]}}),
            {
                "Incomplete": {"output": enumeration("StrataTests")},
                "Complete": {"output": enumeration(
                    "DesignTokensTests", "StrataTests")},
            },
            runner_temp=runner_temp,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        test_actions = [command for command in self.invocations() if "test" in command]
        self.assertEqual(len(test_actions), 3)
        derived_paths = set()
        for command in test_actions:
            self.assertIn("-derivedDataPath", command)
            derived_path = Path(command[command.index("-derivedDataPath") + 1])
            self.assertEqual(derived_path.name, "DerivedData")
            self.assertEqual(derived_path.parent.parent, runner_temp)
            self.assertFalse(derived_path.exists())
            derived_paths.add(derived_path)
        self.assertEqual(len(derived_paths), 1)
        self.assertEqual(list(runner_temp.iterdir()), [])

    def test_host_build_and_test_bound_scratch_path_under_runner_temp(self):
        runner_temp = self.root / "runner-temp"
        runner_temp.mkdir()
        for mode in ("build", "test"):
            with self.subTest(mode=mode):
                self.swift_log.unlink(missing_ok=True)
                environment = os.environ.copy()
                environment.update({
                    "PATH": f"{self.bin}{os.pathsep}{environment['PATH']}",
                    "P190_SWIFT_LOG": str(self.swift_log),
                    "P190_PACKAGE_JSON": "{}",
                    "SWIFT_PACKAGE_ROOT": str(self.root),
                    "RUNNER_TEMP": str(runner_temp),
                })
                result = subprocess.run(
                    [HELPER, mode], text=True, capture_output=True, env=environment)
                self.assertEqual(result.returncode, 0, result.stderr)
                swift_commands = [
                    json.loads(line)
                    for line in self.swift_log.read_text(encoding="utf-8").splitlines()
                ]
                self.assertEqual(swift_commands, [[
                    mode,
                    "--scratch-path", str(runner_temp / "sds-spm-build"),
                    "--cache-path", str(runner_temp / "sds-spm-cache"),
                ]])

    def test_resolves_package_before_listing_schemes(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
            {"Complete": {"output": enumeration(
                "DesignTokensTests", "StrataTests")}},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        swift_commands = [
            json.loads(line) for line in self.swift_log.read_text(encoding="utf-8").splitlines()
        ]
        self.assertEqual(len(swift_commands), 2)
        self.assertEqual(swift_commands[0][:2], ["package", "--cache-path"])
        self.assertEqual(swift_commands[0][3:], ["resolve"])
        self.assertEqual(swift_commands[1][:2], ["package", "--cache-path"])
        self.assertEqual(swift_commands[1][3:], ["dump-package"])

    def test_simulator_override_selects_requested_available_iphone(self):
        requested = "486DBAA5-D880-4904-8288-56D29E435538"
        devices = [
            {"name": "iPhone Fixture", "udid": requested, "isAvailable": True},
            {"name": "Renamed fixture", "udid": requested, "isAvailable": True,
             "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPhone-17"},
        ]
        for device in devices:
            with self.subTest(device=device):
                self.log.unlink(missing_ok=True)
                result = self.run_helper(
                    json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
                    {"Complete": {"output": enumeration(
                        "DesignTokensTests", "StrataTests")}},
                    simulator_id=requested,
                    devices={"com.apple.CoreSimulator.SimRuntime.iOS-27-0": [device]},
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                commands = self.invocations()
                self.assertTrue(any(
                    "id=" + requested in command for command in commands
                    if "-enumerate-tests" in command
                ))

    def test_simulator_override_fails_closed_for_invalid_or_non_iphone(self):
        cases = [
            ("not-a-uuid", {"com.apple.CoreSimulator.SimRuntime.iOS-27-0": []}),
            ("00000000-0000-0000-0000-000000000001", {
                "com.apple.CoreSimulator.SimRuntime.iOS-27-0": [{
                    "name": "iPad TIA434", "udid": "00000000-0000-0000-0000-000000000001",
                    "isAvailable": True,
                }],
            }),
            ("00000000-0000-0000-0000-000000000001", {
                "com.apple.CoreSimulator.SimRuntime.iOS-27-0": [{
                    "name": "iPhone label on an iPad",
                    "udid": "00000000-0000-0000-0000-000000000001",
                    "deviceTypeIdentifier": "com.apple.CoreSimulator.SimDeviceType.iPad-Pro",
                    "isAvailable": True,
                }],
            }),
        ]
        for simulator_id, devices in cases:
            with self.subTest(simulator_id=simulator_id):
                result = self.run_helper(
                    json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
                    {"Complete": {"output": enumeration(
                        "DesignTokensTests", "StrataTests")}},
                    simulator_id=simulator_id,
                    devices=devices,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assert_no_final_test()

    def test_missing_malformed_and_empty_scheme_metadata_fail_closed(self):
        cases = [
            "{}",
            "{not json",
            json.dumps({"workspace": {"name": "Fixture", "schemes": []}}),
        ]
        for schemes_json in cases:
            with self.subTest(schemes_json=schemes_json):
                self.log.unlink(missing_ok=True)
                result = self.run_helper(schemes_json, {})
                self.assertNotEqual(result.returncode, 0)
                self.assert_no_final_test()

    def test_zero_usable_candidates_fails_closed(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Missing", "Malformed"]}}),
            {
                "Missing": {},
                "Malformed": {"raw": "{not json"},
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_two_complete_candidates_are_ambiguous(self):
        complete = enumeration("StrataTests", "DesignTokensTests")
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["CompleteA", "CompleteB"]}}),
            {
                "CompleteA": {"output": complete},
                "CompleteB": {"output": complete},
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 2", result.stderr)
        self.assert_no_final_test()

    def test_candidate_omitting_declared_target_is_incomplete(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Incomplete"]}}),
            {
                "Incomplete": {"output": enumeration(
                    "StrataTests")},
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_enumeration_errors_fail_closed(self):
        metadata = enumeration("StrataTests", "DesignTokensTests")
        metadata["errors"] = [{"message": "enumeration was incomplete"}]
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Errored"]}}),
            {"Errored": {"output": metadata}},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_target_shaped_data_outside_values_fails_closed(self):
        metadata = enumeration("StrataTests")
        metadata["unexpected"] = enumeration("DesignTokensTests")["values"]
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Malformed"]}}),
            {"Malformed": {"output": metadata}},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_malformed_children_hierarchy_fails_closed(self):
        metadata = enumeration("StrataTests", "DesignTokensTests")
        metadata["values"][0]["children"][0]["children"] = {
            "kind": "test",
            "name": "forgedTest()",
        }
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Malformed"]}}),
            {"Malformed": {"output": metadata}},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_missing_enumeration_uses_complete_result_bundle(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Complete"]}}),
            {
                "Complete": {"result": {
                    "testNodes": [{
                        "nodeType": "Unit test bundle",
                        "name": "StrataTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }, {
                        "nodeType": "Unit test bundle",
                        "name": "DesignTokensTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }],
                }},
            },
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        final = [
            command for command in self.invocations()
            if "test" in command and "-enumerate-tests" not in command
        ]
        self.assertEqual(len(final), 1)
        self.assertEqual(final[0][final[0].index("-scheme") + 1],
                         "Complete")

    def test_partial_result_bundle_fails_closed(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Incomplete"]}}),
            {
                "Incomplete": {"result": {
                    "testNodes": [{
                        "nodeType": "Unit test bundle",
                        "name": "StrataTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }, {
                        "nodeType": "Test suite",
                        "name": "DesignTokensTests",
                    }, {
                        "nodeType": "Unit test bundle",
                        "name": "",
                    }, {
                        "nodeType": "Unit test bundle",
                        "name": "DesignTokensTestsExtra",
                    }],
                }},
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_matching_empty_result_bundle_fails_closed(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Empty"]}}),
            {
                "Empty": {"result": {
                    "testNodes": [{
                        "nodeType": "Unit test bundle",
                        "name": "StrataTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }, {
                        "nodeType": "Unit test bundle",
                        "name": "DesignTokensTests",
                        "children": [],
                    }],
                }},
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_missing_result_bundle_fails_closed(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Missing"]}}),
            {"Missing": {}},
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_malformed_or_unextractable_result_bundle_fails_closed(self):
        cases = [
            {"result_raw": "{not json"},
            {
                "result": {
                    "testNodes": [{
                        "nodeType": "Unit test bundle",
                        "name": "StrataTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }, {
                        "nodeType": "Unit test bundle",
                        "name": "DesignTokensTests",
                        "children": [{
                            "nodeType": "Test Case",
                            "name": "testExecutes()",
                        }],
                    }],
                },
                "extraction_exit": 1,
            },
        ]
        for spec in cases:
            with self.subTest(spec=spec):
                self.log.unlink(missing_ok=True)
                result = self.run_helper(
                    json.dumps({"workspace": {"name": "Fixture",
                                              "schemes": ["Invalid"]}}),
                    {"Invalid": spec},
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("found 0", result.stderr)
                self.assert_no_final_test()

    def test_failed_candidate_cannot_use_complete_result_bundle(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Failed"]}}),
            {
                "Failed": {
                    "exit": 1,
                    "result": {
                        "testNodes": [{
                            "nodeType": "Unit test bundle",
                            "name": "StrataTests",
                            "children": [{
                                "nodeType": "Test Case",
                                "name": "testExecutes()",
                            }],
                        }, {
                            "nodeType": "Unit test bundle",
                            "name": "DesignTokensTests",
                            "children": [{
                                "nodeType": "Test Case",
                                "name": "testExecutes()",
                            }],
                        }],
                    },
                },
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_present_enumeration_remains_authoritative(self):
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture",
                                      "schemes": ["Incomplete"]}}),
            {
                "Incomplete": {
                    "output": enumeration("StrataTests"),
                    "result": {
                        "testNodes": [{
                            "nodeType": "Unit test bundle",
                            "name": "StrataTests",
                            "children": [{
                                "nodeType": "Test Case",
                                "name": "testExecutes()",
                            }],
                        }, {
                            "nodeType": "Unit test bundle",
                            "name": "DesignTokensTests",
                            "children": [{
                                "nodeType": "Test Case",
                                "name": "testExecutes()",
                            }],
                        }],
                    },
                },
            },
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("found 0", result.stderr)
        self.assert_no_final_test()

    def test_heavy_lock_wraps_ios_mode_once_and_forwards_exit_codes(self):
        lock_log = self.root / "heavy-lock.log"
        self._write_stub("ci-heavy-lock", """
            #!/usr/bin/env python3
            import json
            import os
            from pathlib import Path
            import subprocess
            import sys

            argv = sys.argv[1:]
            record = {
                "argv": argv,
                "held": os.environ.get("SDS_CI_HEAVY_LOCK_HELD"),
            }
            with Path(os.environ["P190_LOCK_LOG"]).open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record) + "\\n")
            if os.environ.get("P190_LOCK_FAIL"):
                raise SystemExit(int(os.environ["P190_LOCK_FAIL"]))
            sep = argv.index("--")
            completed = subprocess.run(argv[sep + 1:])
            raise SystemExit(completed.returncode)
        """)
        os.environ["P190_LOCK_LOG"] = str(lock_log)
        try:
            schemes = json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}})
            enums = {"Complete": {"output": enumeration("DesignTokensTests", "StrataTests")}}

            result = self.run_helper(schemes, enums, heavy_lock_held=None)
            self.assertEqual(result.returncode, 0, result.stderr)
            lock_calls = [
                json.loads(line)
                for line in lock_log.read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(len(lock_calls), 1)
            self.assertEqual(lock_calls[0]["held"], "1")
            self.assertEqual(
                lock_calls[0]["argv"],
                ["--pool", "xcode", "--slots", "2", "--", str(HELPER.resolve()), "ios"],
            )
            test_actions = [c for c in self.invocations() if "test" in c]
            self.assertEqual(len(test_actions), 2)

            lock_log.unlink(missing_ok=True)
            self.log.unlink(missing_ok=True)
            failed = self.run_helper(
                schemes, enums, heavy_lock_held=None, final_test_exit=42,
            )
            self.assertEqual(failed.returncode, 42)

            lock_log.unlink(missing_ok=True)
            self.log.unlink(missing_ok=True)
            caller_cwd = ROOT.resolve()
            rel_root = os.path.relpath(self.root.resolve(), caller_cwd)
            rel_env = os.environ.copy()
            rel_env.update({
                "PATH": f"{self.bin}{os.pathsep}{rel_env['PATH']}",
                "P190_ENUMERATIONS": json.dumps(enums),
                "P190_LOG": str(self.log),
                "P190_SWIFT_LOG": str(self.swift_log),
                "P190_PACKAGE_JSON": json.dumps({
                    "targets": [
                        {"name": "StrataTests", "type": "test"},
                        {"name": "DesignTokensTests", "type": "test"},
                    ],
                }),
                "P190_SCHEMES_JSON": schemes,
                "SWIFT_PACKAGE_ROOT": rel_root,
                "CDPATH": ".",
            })
            rel_env.pop("SDS_CI_HEAVY_LOCK_HELD", None)
            rel_env.pop("SWIFT_PACKAGE_SIMULATOR_ID", None)
            rel_env.pop("P190_FINAL_TEST_EXIT", None)
            rel_result = subprocess.run(
                ["scripts/ci/swift-package.sh", "ios"],
                cwd=caller_cwd,
                text=True,
                capture_output=True,
                env=rel_env,
            )
            self.assertEqual(rel_result.returncode, 0, rel_result.stderr)
            rel_lock_calls = [
                json.loads(line)
                for line in lock_log.read_text(encoding="utf-8").splitlines()
            ]
            self.assertEqual(len(rel_lock_calls), 1)
            self.assertEqual(
                rel_lock_calls[0]["argv"],
                ["--pool", "xcode", "--slots", "2", "--", str(HELPER.resolve()), "ios"],
            )

            lock_log.unlink(missing_ok=True)
            self.log.unlink(missing_ok=True)
            os.environ["P190_LOCK_FAIL"] = "124"
            lock_failed = self.run_helper(
                json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete", "AlsoComplete"]}}),
                {
                    "Complete": {"output": enumeration("DesignTokensTests", "StrataTests")},
                    "AlsoComplete": {"output": enumeration("DesignTokensTests", "StrataTests")},
                },
                heavy_lock_held=None,
            )
            self.assertEqual(lock_failed.returncode, 124)
            self.assertEqual(self.invocations(), [])
        finally:
            os.environ.pop("P190_LOCK_LOG", None)
            os.environ.pop("P190_LOCK_FAIL", None)

    def test_heavy_lock_is_skipped_when_already_held(self):
        lock_log = self.root / "heavy-lock.log"
        self._write_stub("ci-heavy-lock", """
            #!/usr/bin/env python3
            import os
            from pathlib import Path
            Path(os.environ["P190_LOCK_LOG"]).write_text("called\\n", encoding="utf-8")
            raise SystemExit(99)
        """)
        os.environ["P190_LOCK_LOG"] = str(lock_log)
        try:
            result = self.run_helper(
                json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
                {"Complete": {"output": enumeration("DesignTokensTests", "StrataTests")}},
                heavy_lock_held="1",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(lock_log.exists())
            test_actions = [c for c in self.invocations() if "test" in c]
            self.assertEqual(len(test_actions), 2)
        finally:
            os.environ.pop("P190_LOCK_LOG", None)

    def test_heavy_lock_falls_back_to_direct_xcodebuild_when_absent(self):
        filtered_dirs = [
            entry for entry in os.environ.get("PATH", "").split(os.pathsep)
            if entry and not (Path(entry) / "ci-heavy-lock").exists()
        ]
        path_without_lock = os.pathsep.join([str(self.bin), *filtered_dirs])
        self.assertIsNone(shutil.which("ci-heavy-lock", path=path_without_lock))
        result = self.run_helper(
            json.dumps({"workspace": {"name": "Fixture", "schemes": ["Complete"]}}),
            {"Complete": {"output": enumeration("DesignTokensTests", "StrataTests")}},
            heavy_lock_held=None,
            path_override=path_without_lock,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        test_actions = [c for c in self.invocations() if "test" in c]
        self.assertEqual(len(test_actions), 2)


def run_real_fixture():
    with tempfile.TemporaryDirectory(prefix="swift-package-integration-") as scratch:
        package = Path(scratch)
        shutil.copytree(FIXTURE / "Sources", package / "Sources")
        shutil.copytree(FIXTURE / "Tests", package / "Tests")
        shutil.copy2(FIXTURE / "Package.swift.fixture", package / "Package.swift")
        result_bundle = package / "TestResults.xcresult"
        environment = os.environ.copy()
        environment.update({
            "SWIFT_PACKAGE_ROOT": str(package),
            "SWIFT_PACKAGE_RESULT_BUNDLE_PATH": str(result_bundle),
        })
        result = subprocess.run(
            [HELPER, "ios"],
            text=True,
            capture_output=True,
            env=environment,
        )
        if result.returncode:
            sys.stderr.write(result.stdout)
            sys.stderr.write(result.stderr)
            raise RuntimeError("real two-product Swift fixture failed")
        evidence = subprocess.run(
            [
                "xcrun", "xcresulttool", "get", "test-results", "tests",
                "--path", str(result_bundle),
            ],
            text=True,
            capture_output=True,
            check=True,
        )
        observed = {
            node.get("name")
            for node in walk_json(json.loads(evidence.stdout))
            if (
                isinstance(node, dict)
                and node.get("nodeType") == "Unit test bundle"
                and isinstance(node.get("name"), str)
            )
        }
        expected = {"StrataTests", "DesignTokensTests"}
        if not expected.issubset(observed):
            raise RuntimeError(
                f"missing executed test targets: expected {sorted(expected)}, "
                f"observed {sorted(observed)}"
            )
        print(f"[swift-package-test] executed targets: {', '.join(sorted(expected))}")


def walk_json(value):
    yield value
    if isinstance(value, dict):
        for child in value.values():
            yield from walk_json(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_json(child)


if __name__ == "__main__":
    integration = "--integration" in sys.argv
    if integration:
        sys.argv.remove("--integration")
    outcome = unittest.main(exit=False)
    if not outcome.result.wasSuccessful():
        raise SystemExit(1)
    if integration:
        run_real_fixture()
