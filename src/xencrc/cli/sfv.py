"""SFV CLI commands for creating SFV files."""

from pathlib import Path
from typing import Optional

import click

from ..core.sfv import SFVManager
from ..ui.progress import FileProgressTracker
from ..ui.rich_output import RichConsole
from ..utils.exceptions import BatchOperationError
from ..utils.exceptions import ErrorCollector
from ..utils.exceptions import FileNotFoundError
from ..utils.exceptions import PartialOperationError
from ..utils.exceptions import XenCRCError
from ..utils.exceptions import safe_execute
from ..utils.file_ops import expand_file_patterns


def _create_sfv_with_progress(
    sfv_manager, console, file_paths, output_path, relative, comment
):
    """Helper function to create SFV file with progress indication."""
    if len(file_paths) > 1:
        progress_tracker = FileProgressTracker(console.console)

        # Calculate CRC32 for all files with progress
        def calculate_crc32(file_path: Path) -> str:
            return sfv_manager.calculator.calculate_file_crc32(file_path)

        # Trigger CRC32 calculation with progress (results not used directly here)
        progress_tracker.track_sfv_creation(
            file_paths,
            calculate_crc32,
            max_workers=None,  # Sequential for now to avoid file I/O conflicts
        )

        # Create the SFV file
        sfv_manager.create_sfv_file(
            file_paths, output_path, use_relative_paths=relative, comment=comment
        )
    else:
        # Single file - just create directly
        sfv_manager.create_sfv_file(
            file_paths, output_path, use_relative_paths=relative, comment=comment
        )


# -------------------------
# Internal helper utilities
# -------------------------
def _resolve_output_path(
    output: Optional[Path], file_paths: list[Path], sfv_manager: SFVManager
) -> Path:
    if output:
        output_path = output
        output_path.parent.mkdir(parents=True, exist_ok=True)
        return output_path
    output_dir = file_paths[0].parent if file_paths else Path.cwd()
    return sfv_manager.generate_default_sfv_name(file_paths, output_dir)


def _confirm_overwrite(output_path: Path, console: RichConsole) -> bool:
    if output_path.exists() and not click.confirm(
        f"SFV file '{output_path}' already exists. Overwrite?"
    ):
        console.print_info("Operation cancelled.")
        return False
    return True


def _handle_create_exception(e: Exception, console: RichConsole, ctx) -> None:
    """Centralized exception handling for the create command."""
    if isinstance(e, (BatchOperationError, PartialOperationError)):
        console.print_error(str(e))
        if hasattr(e, "get_error_summary"):
            console.print_info(e.get_error_summary())
        elif hasattr(e, "get_summary"):
            console.print_info(e.get_summary())
        ctx.exit(1)
    if isinstance(e, XenCRCError):
        console.print_error(str(e))
        ctx.exit(1)
    # Fallback for unexpected exceptions
    console.print_error(f"Unexpected error: {e}")
    import traceback

    console.print_error(f"Traceback: {traceback.format_exc()}")
    ctx.exit(1)


def _ensure_success(success: bool, error, console: RichConsole, ctx) -> None:
    """Exit with an error message if success is False."""
    if success:
        return
    console.print_error(f"Failed to create SFV file: {error}")
    ctx.exit(1)


def _log_creation_options(
    console: RichConsole,
    output_path: Path,
    file_count: int,
    relative: bool,
    comment: Optional[str],
) -> None:
    console.print_info(f"Creating SFV file: {output_path}")
    console.print_info(f"Processing {file_count} files...")
    if relative:
        console.print_info("Using relative paths in SFV file")
    if comment:
        console.print_info(f"Adding comment: {comment}")


def _collect_valid_files(
    file_paths: list[Path], error_collector: ErrorCollector
) -> list[Path]:
    valid_files: list[Path] = []
    for file_path in file_paths:
        if file_path.exists() and file_path.is_file():
            valid_files.append(file_path)
            error_collector.add_success(file_path)
        else:
            error_collector.add_error(
                file_path, FileNotFoundError(f"File not found: {file_path}")
            )
    return valid_files


def _print_validation_failures(
    console: RichConsole, error_collector: ErrorCollector
) -> None:
    if error_collector.has_errors():
        console.print_info("All files failed validation:")
        for error_info in error_collector.errors:
            console.print_error(f"  {error_info['filepath']}: {error_info['error']}")


def _print_skipped_warnings(
    console: RichConsole, error_collector: ErrorCollector
) -> None:
    if not error_collector.has_errors():
        return
    console.print_warning(
        f"Skipping {error_collector.get_error_count()} invalid files:"
    )
    for error_info in error_collector.errors:
        console.print_warning(f"  {error_info['filepath']}: {error_info['error']}")


def _print_skipped_note(console: RichConsole, error_collector: ErrorCollector) -> None:
    """Print a post-operation note about skipped files, if any."""
    if error_collector.has_errors():
        console.print_info(
            f"Note: {error_collector.get_error_count()} files were skipped due to errors"
        )


def _ensure_files_found(file_paths: list[Path], console: RichConsole, ctx) -> bool:
    """Ensure we have at least one file; otherwise, print error and exit."""
    if file_paths:
        return True
    console.print_error("No files found matching the specified patterns.")
    ctx.exit(1)
    return False


@click.group()
def sfv():
    """SFV file operations."""
    pass


@sfv.command()
@click.argument("files", nargs=-1, required=True)
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    help="Output SFV filename (default: auto-generated)",
)
@click.option("--relative", "-r", is_flag=True, help="Use relative paths in SFV file")
@click.option("--comment", "-c", help="Add comment to SFV header")
@click.pass_context
def create(ctx, files, output, relative, comment):
    """Generate SFV file from files.

    Calculate CRC32 checksums for the specified files and create an SFV file
    containing the filename and checksum pairs for verification purposes.

    Examples:
        xencrc sfv create *.mkv
        xencrc sfv create --output release.sfv --relative *.mp4
        xencrc sfv create --comment "Release v1.0" --output files.sfv *.avi
    """
    _run_create(ctx, files, output, relative, comment)


def _run_create(ctx, files, output, relative, comment) -> None:
    """Implementation for the create command (split out to reduce complexity)."""
    # Get global options from context
    recursive = (
        ctx.parent.obj.get("recursive", False)
        if ctx.parent and ctx.parent.obj
        else False
    )
    exclude_patterns = (
        ctx.parent.obj.get("exclude", []) if ctx.parent and ctx.parent.obj else []
    )

    console = RichConsole()

    try:
        # Expand file patterns
        file_paths = expand_file_patterns(
            list(files), recursive=recursive, exclude_patterns=exclude_patterns
        )

        if not file_paths:
            console.print_error("No files found matching the specified patterns.")
            ctx.exit(1)

        # Initialize SFV manager
        sfv_manager = SFVManager()

        # Determine output path
        output_path = _resolve_output_path(output, file_paths, sfv_manager)

        # Check if output file already exists
        if not _confirm_overwrite(output_path, console):
            return

        # Show what we're going to do
        _log_creation_options(console, output_path, len(file_paths), relative, comment)

        # Create SFV file with comprehensive error handling
        error_collector = ErrorCollector("SFV creation")

        # Validate all files first
        valid_files = _collect_valid_files(file_paths, error_collector)

        if not valid_files:
            console.print_error("No valid files found for SFV creation.")
            _print_validation_failures(console, error_collector)
            ctx.exit(1)

        _print_skipped_warnings(console, error_collector)

        # Create SFV file with progress indication and error handling
        success, _, error = safe_execute(
            f"create SFV file {output_path}",
            _create_sfv_with_progress,
            sfv_manager,
            console,
            valid_files,
            output_path,
            relative,
            comment,
        )

        if not success:
            console.print_error(f"Failed to create SFV file: {error}")
            ctx.exit(1)

        console.print_success(f"Successfully created SFV file: {output_path}")
        console.print_info(f"Included {len(valid_files)} files in SFV")

        if error_collector.has_errors():
            console.print_info(
                f"Note: {error_collector.get_error_count()} files were skipped due to errors"
            )

    except (BatchOperationError, PartialOperationError) as e:
        console.print_error(str(e))
        if hasattr(e, "get_error_summary"):
            console.print_info(e.get_error_summary())
        elif hasattr(e, "get_summary"):
            console.print_info(e.get_summary())
        ctx.exit(1)
    except XenCRCError as e:
        console.print_error(str(e))
        ctx.exit(1)
    except click.ClickException:
        # Re-raise Click exceptions (like Exit) without modification
        raise
    except Exception as e:
        console.print_error(f"Unexpected error: {e}")
        import traceback

        console.print_error(f"Traceback: {traceback.format_exc()}")
        ctx.exit(1)
