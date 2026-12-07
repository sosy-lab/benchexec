#!/usr/bin/env python3

# This file is part of BenchExec, a framework for reliable benchmarking:
# https://github.com/sosy-lab/benchexec
#
# SPDX-FileCopyrightText: 2007-2020 Dirk Beyer <https://www.sosy-lab.org>
#
# SPDX-License-Identifier: Apache-2.0

"""
Test a tool-info module in a Podman container,
as vcloud-benchmark.py uses it if a container image is given.

This is the counterpart of benchexec.test_tool_info for this use case:
The tool-info module is loaded in a container of the given image,
it is called in the same way as vcloud-benchmark.py calls it,
and everything that it returns is printed.
The actual tool needs to be present in the given tool directory,
because the tool-info module typically executes it in the container
in order to determine the version of the tool.

Example:
    test_tool_info_podman.py TOOL --tool-directory DIR --container-image IMAGE
"""

import argparse
import importlib.util
import logging
import os
import platform
import shutil
import sys

sys.dont_write_bytecode = True  # prevent creation of .pyc files
_CONTRIB_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _CONTRIB_DIR)
sys.path.insert(0, os.path.dirname(_CONTRIB_DIR))

from benchexec import (  # noqa: E402
    BenchExecException,
    test_tool_info,
    tooladapter,
    util,
)

# The script has a name that is not a valid module name, so we load it manually.
_spec = importlib.util.spec_from_file_location(
    "vcloud_benchmark", os.path.join(_CONTRIB_DIR, "vcloud-benchmark.py")
)
vcloud_benchmark = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vcloud_benchmark)


def main(argv=None):
    """
    A simple command-line interface to print information provided by a tool info
    that is loaded in a Podman container.
    """
    if argv is None:
        argv = sys.argv

    parser = argparse.ArgumentParser(
        fromfile_prefix_chars="@",
        description="""Test a tool info for BenchExec in a Podman container,
           as it is used by BenchCloud if a container image is given,
           and print out all relevant information this tool info provides.
           Part of BenchExec: https://github.com/sosy-lab/benchexec/""",
    )
    parser.add_argument("tool", metavar="TOOL", help="name of tool info to test")
    parser.add_argument(
        "--tool-directory",
        required=True,
        help="look for tool in given directory, which is mounted into the container",
        metavar="DIR",
        type=util.non_empty_str,
    )
    parser.add_argument(
        "--container-image",
        required=True,
        dest="containerImage",
        help="container image in which the tool info is loaded and the tool is executed",
        metavar="IMAGE",
        type=util.non_empty_str,
    )
    parser.add_argument(
        "--tool-output",
        metavar="OUTPUT_FILE",
        nargs="+",
        type=argparse.FileType("r"),
        help="optional names of text files with example outputs of a tool run",
    )
    parser.add_argument(
        "--task-definition",
        metavar="TASK_DEF_FILE",
        nargs="+",
        default=[],
        type=argparse.FileType("r"),
        help="optional name of task-definition files to test the module with",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="enable debug output",
    )

    options = parser.parse_args(argv[1:])
    logging.basicConfig(
        format=test_tool_info.COLOR_WARNING
        + "%(levelname)s: %(message)s"
        + test_tool_info.COLOR_DEFAULT,
        level=logging.DEBUG if options.debug else logging.INFO,
    )
    if not shutil.which("podman"):
        sys.exit("Error: Podman is necessary for this test, but it is not installed.")

    test_tool_info.print_value("Name of tool module", options.tool)
    test_tool_info.print_value("Python version", platform.python_version())
    try:
        options.containerImage = vcloud_benchmark.resolve_container_image(
            options.containerImage
        )
        test_tool_info.print_value("Container image", options.containerImage)

        tool_module, tool = vcloud_benchmark.load_tool_info_in_container(
            options.tool, options
        )
        try:
            test_tool_info.print_value("Full name of tool module", tool_module)
            tool_locator = tooladapter.create_tool_locator(options)
            executable = test_tool_info.print_tool_info(tool, tool_locator)
            dummy_cmdline = test_tool_info.print_standard_task_cmdlines(
                tool, executable
            )
            for task_def_file in options.task_definition:
                test_tool_info.print_task_cmdline(tool, executable, task_def_file)

            if options.tool_output:
                for file in options.tool_output:
                    test_tool_info.analyze_tool_output(tool, file, dummy_cmdline)
        finally:
            tool.close()

    except BenchExecException as e:
        sys.exit("Error: " + str(e))


if __name__ == "__main__":
    main()
