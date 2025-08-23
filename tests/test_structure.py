"""Test basic project structure and imports."""

import pytest
from pathlib import Path


def test_package_imports():
    """Test that all package modules can be imported."""
    import xencrc
    import xencrc.cli
    import xencrc.core
    import xencrc.ui
    import xencrc.utils

    assert xencrc.__version__ == "1.0.0"


def test_cli_main_import():
    """Test that CLI main module can be imported."""
    from xencrc.cli.main import cli

    assert cli is not None


def test_project_structure():
    """Test that the project structure is correct."""
    src_dir = Path("src/xencrc")
    assert src_dir.exists()
    assert (src_dir / "__init__.py").exists()
    assert (src_dir / "__main__.py").exists()
    assert (src_dir / "cli" / "__init__.py").exists()
    assert (src_dir / "core" / "__init__.py").exists()
    assert (src_dir / "ui" / "__init__.py").exists()
    assert (src_dir / "utils" / "__init__.py").exists()
