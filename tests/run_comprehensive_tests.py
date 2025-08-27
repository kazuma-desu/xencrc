#!/usr/bin/env python3
"""
Comprehensive test runner for XenCRC.

This script runs the complete test suite with various configurations
and generates comprehensive coverage reports.
"""

import subprocess
import sys
import time
from pathlib import Path


def run_command(cmd, description):
    """Run a command and report results."""
    print(f"\n{'=' * 60}")
    print(f"Running: {description}")
    print(f"Command: {' '.join(cmd)}")
    print("=" * 60)

    start_time = time.time()
    result = subprocess.run(cmd, capture_output=True, text=True)
    end_time = time.time()

    print(f"Duration: {end_time - start_time:.2f} seconds")
    print(f"Exit code: {result.returncode}")

    if result.stdout:
        print("STDOUT:")
        print(result.stdout)

    if result.stderr:
        print("STDERR:")
        print(result.stderr)

    return result.returncode == 0


def main():
    """Run comprehensive test suite."""
    print("XenCRC Comprehensive Test Suite")
    print("=" * 60)

    # Change to project root
    project_root = Path(__file__).parent.parent
    import os

    os.chdir(project_root)

    # Common paths
    tests_dir = "tests/"
    src_dir = "src/xencrc"

    success_count = 0
    total_tests = 0

    # Test configurations
    test_configs = [
        (["uv", "run", "pytest", tests_dir, "-v"], "Basic test suite"),
        (["uv", "run", "pytest", tests_dir, "-m", "not slow", "-v"], "Fast tests only"),
        (
            ["uv", "run", "pytest", f"{tests_dir}test_integration.py", "-v"],
            "Integration tests",
        ),
        (
            [
                "uv",
                "run",
                "pytest",
                f"{tests_dir}test_performance.py",
                "-m",
                "performance",
                "-v",
            ],
            "Performance tests",
        ),
        (
            ["uv", "run", "pytest", f"{tests_dir}test_coverage.py", "-v"],
            "Coverage tests",
        ),
        (
            [
                "uv",
                "run",
                "pytest",
                f"--cov={src_dir}",
                "--cov-report=term-missing",
                "--cov-report=html",
                tests_dir,
            ],
            "Coverage analysis",
        ),
        (["uv", "run", "ruff", "check", src_dir, tests_dir], "Linting check"),
        (["uv", "run", "black", "--check", src_dir, tests_dir], "Format check"),
        (["uv", "run", "mypy", src_dir], "Type checking"),
    ]

    # Run each test configuration
    for cmd, description in test_configs:
        total_tests += 1
        if run_command(cmd, description):
            success_count += 1
            print(f"✅ {description} - PASSED")
        else:
            print(f"❌ {description} - FAILED")

    # Summary
    print(f"\n{'=' * 60}")
    print("COMPREHENSIVE TEST SUMMARY")
    print("=" * 60)
    print(f"Total test configurations: {total_tests}")
    print(f"Successful: {success_count}")
    print(f"Failed: {total_tests - success_count}")
    print(f"Success rate: {success_count / total_tests * 100:.1f}%")

    if success_count == total_tests:
        print("\n🎉 All tests passed! The codebase is ready for production.")
        return 0
    else:
        print(
            f"\n⚠️  {total_tests - success_count} test configuration(s) failed. Please review the output above."
        )
        return 1


if __name__ == "__main__":
    sys.exit(main())
