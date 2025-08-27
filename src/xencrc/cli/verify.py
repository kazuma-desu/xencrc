"""Verify CLI commands for checking CRC32 checksums in filenames and SFV files."""

from pathlib import Path
from typing import List

import click

from ..core.models import VerificationResult
from ..core.models import VerificationStatus
from ..core.patterns import PatternManager
from ..core.sfv import SFVManager
from ..ui.rich_output import RichConsole
from ..utils.exceptions import BatchOperationError
from ..utils.exceptions import ErrorCollector
from ..utils.exceptions import FileAccessError
from ..utils.exceptions import FileNotFoundError
from ..utils.exceptions import PartialOperationError
from ..utils.exceptions import SFVParseError
from ..utils.exceptions import XenCRCError
from ..utils.exceptions import safe_execute
from ..utils.file_ops import expand_file_patterns


@click.group()
def verify():
    """Verify checksums in filenames and SFV files."""
    pass


@verify.command()
@click.argument("files", nargs=-1, required=True)
@click.option("--quiet", "-q", is_flag=True, help="Only show failures and summary")
@click.option(
    "--verbose", "-v", is_flag=True, help="Show detailed information for each file"
)
@click.option(
    "--continue",
    "-c",
    "continue_on_error",
    is_flag=True,
    help="Continue processing after errors",
)
@click.option(
    "--unsafe-patterns",
    is_flag=True,
    help="Enable potentially ambiguous pattern matching",
)
@click.pass_context
def filename(ctx, files, quiet, verbose, continue_on_error, unsafe_patterns):
    """Verify CRC32 checksums embedded in filenames against actual file content.

    Extract CRC32 checksums from filenames and compare them with the actual
    calculated CRC32 values of the files to detect corruption or modification.

    Examples:
        xencrc verify filename *.mkv
        xencrc verify filename --quiet --continue *.mp4
        xencrc verify filename --verbose --unsafe-patterns video[ABCD1234].avi
    """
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

    # Expand file patterns
    file_paths = expand_file_patterns(
        list(files), recursive=recursive, exclude_patterns=exclude_patterns
    )

    if not file_paths:
        console.print_error("No files found matching the specified patterns.")
        ctx.exit(1)

    try:
        # Initialize managers
        sfv_manager = SFVManager()
        pattern_manager = PatternManager(allow_unsafe_patterns=unsafe_patterns)

        # Verify files with comprehensive error handling
        error_collector = ErrorCollector("Filename verification")
        results: List[VerificationResult] = []

        # Show progress for multiple files
        if len(file_paths) > 1 and not quiet:
            progress = console.create_progress_bar(len(file_paths), "Verifying files")
            with progress:
                task = progress.add_task("Verifying", total=len(file_paths))

                for file_path in file_paths:
                    success, file_results, error = safe_execute(
                        f"verify filename CRC32 for {file_path}",
                        sfv_manager.verify_filename_crc32,
                        [file_path],
                        pattern_manager,
                    )

                    if success:
                        results.extend(file_results)
                        error_collector.add_success(file_path)

                        # Check for verification errors in results
                        has_verification_error = any(
                            result.status == VerificationStatus.ERROR
                            for result in file_results
                        )

                        if has_verification_error and not continue_on_error:
                            # Add error details from verification results
                            for result in file_results:
                                if (
                                    result.status == VerificationStatus.ERROR
                                    and result.error_message
                                ):
                                    error_collector.add_error(
                                        file_path, Exception(result.error_message)
                                    )
                            break
                    else:
                        error_collector.add_error(file_path, error)
                        if not continue_on_error:
                            break

                    progress.update(task, advance=1)
        else:
            # Process without progress bar for single file or quiet mode
            for file_path in file_paths:
                success, file_results, error = safe_execute(
                    f"verify filename CRC32 for {file_path}",
                    sfv_manager.verify_filename_crc32,
                    [file_path],
                    pattern_manager,
                )

                if success:
                    results.extend(file_results)
                    error_collector.add_success(file_path)

                    # Check for verification errors in results
                    has_verification_error = any(
                        result.status == VerificationStatus.ERROR
                        for result in file_results
                    )

                    if has_verification_error and not continue_on_error:
                        # Add error details from verification results
                        for result in file_results:
                            if (
                                result.status == VerificationStatus.ERROR
                                and result.error_message
                            ):
                                error_collector.add_error(
                                    file_path, Exception(result.error_message)
                                )
                        break
                else:
                    error_collector.add_error(file_path, error)
                    if not continue_on_error:
                        break

        # Handle errors based on continue-on-error preference
        if error_collector.has_errors():
            console.print_error(
                f"Encountered {error_collector.get_error_count()} errors during verification:"
            )
            for error_info in error_collector.errors:
                console.print_error(
                    f"  {error_info['filepath']}: {error_info['error']}"
                )

            if not continue_on_error:
                console.print_error(
                    "Verification stopped due to errors. Use --continue to process all files."
                )
                ctx.exit(1)

        if not results:
            console.print_error("No files could be verified.")
            if error_collector.has_errors():
                console.print_info(
                    "All verification attempts failed due to errors shown above."
                )
            ctx.exit(1)

        # Display results
        console.print_verification_results(
            results, show_passed=not quiet, quiet=quiet, verbose=verbose
        )

        # Exit with error code if any verifications failed
        failed_count = sum(
            1
            for r in results
            if r.status
            in (
                VerificationStatus.FAIL,
                VerificationStatus.ERROR,
                VerificationStatus.MISSING,
            )
        )

        # Combine verification failures with processing errors
        total_errors = failed_count + error_collector.get_error_count()
        if total_errors > 0:
            # Always exit with error code if there were failures
            # continue_on_error affects processing behavior, not final exit code
            ctx.exit(1)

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


@verify.command()
@click.argument("sfv_file", type=click.Path(exists=True, path_type=Path))
@click.option("--quiet", "-q", is_flag=True, help="Only show failures and summary")
@click.option(
    "--verbose", "-v", is_flag=True, help="Show detailed information for each file"
)
@click.option(
    "--continue",
    "-c",
    "continue_on_error",
    is_flag=True,
    help="Continue processing after errors",
)
@click.pass_context
def sfv(ctx, sfv_file, quiet, verbose, continue_on_error):
    """Verify all files listed in an SFV file.

    Parse the SFV file and verify the CRC32 checksums of all listed files
    against their actual calculated values to detect corruption or modification.

    Examples:
        xencrc verify sfv release.sfv
        xencrc verify sfv --quiet --continue files.sfv
        xencrc verify sfv --verbose checksums.sfv
    """
    console = RichConsole()

    # Initialize SFV manager
    sfv_manager = SFVManager()

    # Verify SFV file with comprehensive error handling
    if not quiet:
        console.print_info(f"Verifying SFV file: {sfv_file}")

    success, results, error = safe_execute(
        f"verify SFV file {sfv_file}", sfv_manager.verify_sfv_file, sfv_file
    )

    if not success:
        if isinstance(error, SFVParseError):
            console.print_error(f"SFV parsing error: {error}")
        elif isinstance(error, (FileNotFoundError, FileAccessError)):
            console.print_error(str(error))
        else:
            console.print_error(f"Failed to verify SFV file: {error}")
        ctx.exit(1)

    if not results:
        console.print_error("No files found in SFV file.")
        ctx.exit(1)

    # Check for errors and handle continue_on_error
    error_results = [r for r in results if r.status == VerificationStatus.ERROR]
    if error_results and not continue_on_error:
        console.print_error("Verification encountered errors:")
        for result in error_results:
            if result.error_message:
                console.print_error(f"{result.filepath}: {result.error_message}")
        console.print_error("Use --continue to process all files despite errors.")
        ctx.exit(1)

    try:
        # Display results
        console.print_verification_results(
            results, show_passed=not quiet, quiet=quiet, verbose=verbose
        )

        # Exit with error code if any verifications failed
        failed_count = sum(
            1
            for r in results
            if r.status
            in (
                VerificationStatus.FAIL,
                VerificationStatus.ERROR,
                VerificationStatus.MISSING,
            )
        )

        if failed_count > 0:
            ctx.exit(1)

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
