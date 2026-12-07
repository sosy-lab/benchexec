# This file is part of BenchExec, a framework for reliable benchmarking:
# https://github.com/sosy-lab/benchexec
#
# SPDX-FileCopyrightText: 2007-2020 Dirk Beyer <https://www.sosy-lab.org>
#
# SPDX-License-Identifier: Apache-2.0

import importlib.util
import os
import subprocess
import tempfile
import types
import unittest
from unittest import mock

from vcloud import benchmarkclient_executor
from vcloud.podman_containerized_tool import (
    TOOL_DIRECTORY_MOUNT_POINT,
    PodmanContainerizedTool,
)

from benchexec import BenchExecException
from benchexec.containerized_tool import ContainerizedTool

# The script has a name that is not a valid module name, so we load it manually.
_spec = importlib.util.spec_from_file_location(
    "vcloud_benchmark",
    os.path.join(os.path.dirname(__file__), "vcloud-benchmark.py"),
)
vcloud_benchmark = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vcloud_benchmark)

DIGEST = "sha256:" + "0123456789abcdef" * 4


def fake_podman(pull_returncode=0, inspect_stdout=DIGEST + "\n", exists_returncode=0):
    """Create a replacement for subprocess.run that behaves like podman."""

    def run(cmd, **_kwargs):
        if cmd[:3] == ["podman", "image", "exists"]:
            return subprocess.CompletedProcess(cmd, exists_returncode)
        if cmd[:3] == ["podman", "image", "pull"]:
            return subprocess.CompletedProcess(cmd, pull_returncode)
        if cmd[:3] == ["podman", "image", "inspect"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=inspect_stdout)
        raise AssertionError(f"Unexpected command {cmd}")

    return mock.patch.object(
        vcloud_benchmark.subprocess, "run", side_effect=run, autospec=True
    )


class TestResolveContainerImage(unittest.TestCase):
    def test_tag_is_replaced_by_digest(self):
        for image, repository in [
            ("image", "image"),
            ("image:latest", "image"),
            ("image:1.2.3", "image"),
            ("registry.example.org/group/image", "registry.example.org/group/image"),
            ("registry.example.org/group/image:1", "registry.example.org/group/image"),
            # A colon before the last slash is the port of the registry, not a tag.
            ("localhost:5000/image", "localhost:5000/image"),
            ("localhost:5000/image:1", "localhost:5000/image"),
            ("localhost:5000/group/image:1", "localhost:5000/group/image"),
        ]:
            with self.subTest(image=image), fake_podman():
                self.assertEqual(
                    vcloud_benchmark.resolve_container_image(image),
                    f"{repository}@{DIGEST}",
                )

    def test_image_with_digest_is_unchanged(self):
        for image in [
            f"image@{DIGEST}",
            f"image:1@{DIGEST}",
            f"localhost:5000/group/image@{DIGEST}",
        ]:
            with self.subTest(image=image), fake_podman() as run:
                self.assertEqual(vcloud_benchmark.resolve_container_image(image), image)
                run.assert_not_called()

    def test_podman_is_called_with_given_image(self):
        image = "registry.example.org/group/image:1"
        with fake_podman() as run:
            vcloud_benchmark.resolve_container_image(image)

        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(
            commands,
            [
                ["podman", "image", "exists", image],
                ["podman", "image", "inspect", image, "--format", "{{.Digest}}"],
            ],
        )

    def test_missing_image_is_pulled(self):
        image = "registry.example.org/group/image:1"
        with fake_podman(exists_returncode=1) as run:
            self.assertEqual(
                vcloud_benchmark.resolve_container_image(image),
                f"registry.example.org/group/image@{DIGEST}",
            )

        commands = [call.args[0] for call in run.call_args_list]
        self.assertEqual(
            commands,
            [
                ["podman", "image", "exists", image],
                ["podman", "image", "pull", "--quiet", image],
                ["podman", "image", "inspect", image, "--format", "{{.Digest}}"],
            ],
        )

    def test_failing_pull_is_an_error(self):
        with fake_podman(exists_returncode=1, pull_returncode=125) as run:
            self.assertRaisesRegex(
                BenchExecException,
                "Cannot pull container image:missing",
                vcloud_benchmark.resolve_container_image,
                "image:missing",
            )
            # Stop after the existence check and failed pull.
            self.assertEqual(run.call_count, 2)

    def test_failing_exists_check_is_an_error(self):
        with fake_podman(exists_returncode=125) as run:
            self.assertRaisesRegex(
                BenchExecException,
                "Cannot check whether container image image:1 exists locally.",
                vcloud_benchmark.resolve_container_image,
                "image:1",
            )
            run.assert_called_once_with(
                ["podman", "image", "exists", "image:1"],
            )

    def test_missing_digest_is_an_error(self):
        for output in ["", "\n", "<none>\n", "Error: image not known\n"]:
            with self.subTest(output=output), fake_podman(inspect_stdout=output):
                self.assertRaisesRegex(
                    BenchExecException,
                    "Cannot determine digest of container image:1",
                    vcloud_benchmark.resolve_container_image,
                    "image:1",
                )


class TestHandleCloudResults(unittest.TestCase):
    def handle_result_of_single_run(self, container_image):
        """Process the result of a single run and return the values given to the run."""
        with tempfile.TemporaryDirectory() as log_folder:
            log_file = os.path.join(log_folder, "run.log")
            with open(log_file, "w"):
                pass
            with open(log_file + ".data", "w") as data_file:
                data_file.write("cputime=1.0s\nwalltime=2.0s\nmemory=100B\n")
                data_file.write("returnvalue=0\nrunId=42\n")

            run = mock.Mock(log_file=log_file)
            run_set = mock.Mock(runs=[run])
            run_set.should_be_executed.return_value = True
            benchmark = mock.Mock(log_folder=log_folder, run_sets=[run_set])
            benchmark.config.containerImage = container_image
            benchmark.config.debug = False

            # hostInformation.txt is missing, which is irrelevant here
            with self.assertLogs(level="WARNING"):
                benchmarkclient_executor.handleCloudResults(
                    benchmark, mock.Mock(), None, None
                )

        run.set_result.assert_called_once()
        return run.set_result.call_args.args[0]

    def test_container_image_is_stored_with_run_results(self):
        image = f"registry.example.org/image@{DIGEST}"
        values = self.handle_result_of_single_run(image)
        self.assertEqual(values["vcloud-containerImage"], image)
        self.assertEqual(values["vcloud-runId"], "42")

    def test_no_container_image(self):
        values = self.handle_result_of_single_run(None)
        self.assertNotIn("vcloud-containerImage", values)
        self.assertEqual(values["vcloud-runId"], "42")


class TestPodmanContainerizedToolPaths(unittest.TestCase):
    def create_tool(self, tool_directory, mock_result):
        """
        Create a PodmanContainerizedTool without container,
        whose tool-info module returns mock_result for every method.
        """
        config = types.SimpleNamespace(tool_directory=tool_directory)
        # Skip starting the worker process, creating the container,
        # and loading the tool-info module in it
        with mock.patch.object(ContainerizedTool, "__init__", return_value=None):
            tool = PodmanContainerizedTool("dummy_module", config, "dummy-image")
        # ContainerizedTool calls the tool-info module with _forward_call().
        # The mock returns mock_result instead, and it records the arguments,
        # so the tests can check which paths would be passed to the module.
        tool._forward_call = mock.Mock(return_value=mock_result)
        return tool

    def test_executable(self):
        for tool_directory, executable, expected_executable in [
            ("/tool", TOOL_DIRECTORY_MOUNT_POINT + "/bin/dummy", "/tool/bin/dummy"),
            ("../tool", "bin/dummy", "../tool/bin/dummy"),
            (".", "dummy", "./dummy"),
        ]:
            with self.subTest(tool_directory=tool_directory, executable=executable):
                tool = self.create_tool(tool_directory, executable)
                self.assertEqual(tool.executable(None), expected_executable)

    def test_outside_of_tool_directory(self):
        for executable in ["/usr/bin/dummy", "../dummy"]:
            with self.subTest(executable=executable):
                tool = self.create_tool("/tool", executable)
                with self.assertRaises(BenchExecException):
                    tool.executable(None)
        for program_file in ["/usr/lib", "../lib"]:
            with self.subTest(program_file=program_file):
                tool = self.create_tool("/tool", [program_file])
                with self.assertRaises(BenchExecException):
                    tool.program_files("/tool/bin/dummy")
        with self.assertRaises(BenchExecException):
            self.create_tool("/tool", "1.0").version("/usr/bin/dummy")

    def test_program_files(self):
        tool = self.create_tool("/tool", [TOOL_DIRECTORY_MOUNT_POINT + "/bin", "lib"])
        self.assertEqual(
            tool.program_files("/tool/bin/dummy"), ["/tool/bin", "/tool/lib"]
        )
        tool._forward_call.assert_called_once_with(
            "program_files", (TOOL_DIRECTORY_MOUNT_POINT + "/bin/dummy",), {}
        )
