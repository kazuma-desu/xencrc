"""Edit CLI commands for adding and removing CRC32 checksums in filenames."""

from typing import List

import click

from ..core.filename import FilenameManager
from ..core.models import FileOperation
from ..ui.rich_output import RichConsole
from ..utils.exceptions import BatchOperationError
from ..utils.exceptions import ErrorCollector
from ..utils.exceptions import PartialOperationError
from ..utils.exceptions import XenCRCError
from ..utils.exceptions import safe_execute
from ..utils.file_ops import expand_file_patterns


@click.group()
def edit():
    """Modify CRC32 checksums in filenames."""
    pass


@edit.command()
@click.argument("files", nargs=-1, required=True)
@click.option(
    "--format",
    "-f",
    default="[{crc}]",
    help="CRC32 format template (default: [ABCD1234])",
)
@click.option(
    "--position",
    "-p",
    type=click.Choice(["end", "before-ext"]),
    default="before-ext",
    help="Position to place CRC32 (default: before-ext)",
)
@click.option(
    "--force", is_flag=True, help="Overwrite existing CRC32 checksums in filenames"
)
@click.option(
    "--unsafe-patterns",
    is_flag=True,
    help="Enable potentially ambiguous pattern matching",
)
@click.option(
    "--dry-run", "-n", is_flag=True, help="Preview changes without executing them"
)
@click.pass_context
def add(ctx, files, format, position, force, unsafe_patterns, dry_run):
    """Add CRC32 checksums to filenames.

    Calculate CRC32 checksums for the specified files and add them to the filenames
    using the specified format and position.

    Examples:
        xencrc edit add *.mkv
        xencrc edit add --format "({crc})" --position end *.mp4
        xencrc edit add --force --dry-run video.avi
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

    try:
        # Expand file patterns
        file_paths = expand_file_patterns(
            list(files), recursive=recursive, exclude_patterns=exclude_patterns
        )

        if not file_paths:
            console.print_error("No files found matching the specified patterns.")
            ctx.exit(1)

        # Initialize filename manager
        filename_manager = FilenameManager(allow_unsafe_patterns=unsafe_patterns)

        # Process files with comprehensive error handling
        error_collector = ErrorCollector("Add CRC32")
        operations: List[FileOperation] = []

        for file_path in file_paths:
            success, operation, error = safe_execute(
                f"add CRC32 to {file_path}",
                filename_manager.add_crc32_to_filename,
                file_path,
                position=position,
                format_template=format,
                force=force,
            )

            if success:
                # Set dry_run flag on operation
                operation.dry_run = dry_run
                operations.append(operation)
                error_collector.add_success(file_path)
            else:
                error_collector.add_error(
                    file_path,
                    error,
                    {"position": position, "format": format, "force": force},
                )

        # Handle errors based on continue-on-error preference
        # For edit commands, we'll continue by default but show errors
        if error_collector.has_errors():
            console.print_error(
                f"Encountered {error_collector.get_error_count()} errors:"
            )
            for error_info in error_collector.errors:
                console.print_error(
                    f"  {error_info['filepath']}: {error_info['error']}"
                )

        if not operations:
            console.print_error("No files could be processed.")
            if error_collector.has_errors():
                console.print_info("All operations failed due to errors shown above.")
            ctx.exit(1)

        # Display operations
        console.print_file_operations(operations, dry_run=dry_run)

        # Execute operations if not dry run
        if not dry_run:
            execution_collector = ErrorCollector("Execute file operations")

            for operation in operations:
                success, result, error = safe_execute(
                    f"execute operation on {operation.original_path}",
                    filename_manager.execute_operation,
                    operation,
                )

                if success and result:
                    execution_collector.add_success(operation.original_path)
                else:
                    execution_collector.add_error(
                        operation.original_path, error or Exception("Operation failed")
                    )

            # Report execution results
            if execution_collector.has_errors():
                console.print_error(
                    f"Failed to execute {execution_collector.get_error_count()} operations:"
                )
                for error_info in execution_collector.errors:
                    console.print_error(
                        f"  {error_info['filepath']}: {error_info['error']}"
                    )

            if execution_collector.get_success_count() > 0:
                console.print_success(
                    f"Successfully processed {execution_collector.get_success_count()} of {len(operations)} files."
                )

            # Combine both error collectors for final status
            total_errors = (
                error_collector.get_error_count()
                + execution_collector.get_error_count()
            )
            if total_errors > 0 and execution_collector.get_success_count() == 0:
                ctx.exit(1)

        # Show summary
        console.print_operation_summary(operations)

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


@edit.command()
@click.argument("files", nargs=-1, required=True)
@click.option("--pattern", "-p", help="Custom regex pattern for CRC32 detection")
@click.option(
    "--all",
    "-a",
    "remove_all",
    is_flag=True,
    help="Remove all CRC32 patterns from filenames",
)
@click.option(
    "--unsafe-patterns",
    is_flag=True,
    help="Enable potentially ambiguous pattern matching",
)
@click.option(
    "--dry-run", "-n", is_flag=True, help="Preview changes without executing them"
)
@click.pass_context
def remove(ctx, files, pattern, remove_all, unsafe_patterns, dry_run):
    """Remove CRC32 checksums from filenames.

    Detect and remove CRC32 checksums from the specified filenames using
    built-in patterns or a custom regex pattern.

    Examples:
        xencrc edit remove *.mkv
        xencrc edit remove --pattern "\\[([A-F0-9]{8})\\]" *.mp4
        xencrc edit remove --all --dry-run video.avi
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

    try:
        # Expand file patterns
        file_paths = expand_file_patterns(
            list(files), recursive=recursive, exclude_patterns=exclude_patterns
        )

        if not file_paths:
            console.print_error("No files found matching the specified patterns.")
            ctx.exit(1)

        # Initialize filename manager
        filename_manager = FilenameManager(allow_unsafe_patterns=unsafe_patterns)

        # Process files with comprehensive error handling
        error_collector = ErrorCollector("Remove CRC32")
        operations: List[FileOperation] = []
        skipped_count = 0

        for file_path in file_paths:
            success, operation, error = safe_execute(
                f"remove CRC32 from {file_path}",
                filename_manager.remove_crc32_from_filename,
                file_path,
                custom_pattern=pattern,
                remove_all=remove_all,
            )

            if success:
                # Set dry_run flag on operation
                operation.dry_run = dry_run

                if hasattr(operation, "is_noop") and operation.is_noop:
                    skipped_count += 1

                operations.append(operation)
                error_collector.add_success(file_path)
            else:
                error_collector.add_error(
                    file_path, error, {"pattern": pattern, "remove_all": remove_all}
                )

        # Handle errors based on continue-on-error preference
        if error_collector.has_errors():
            console.print_error(
                f"Encountered {error_collector.get_error_count()} errors:"
            )
            for error_info in error_collector.errors:
                console.print_error(
                    f"  {error_info['filepath']}: {error_info['error']}"
                )

        if not operations:
            console.print_error("No files could be processed.")
            if error_collector.has_errors():
                console.print_info("All operations failed due to errors shown above.")
            ctx.exit(1)

        # Display operations
        console.print_file_operations(operations, dry_run=dry_run)

        # Execute operations if not dry run
        if not dry_run:
            execution_collector = ErrorCollector("Execute remove operations")

            for operation in operations:
                success, result, error = safe_execute(
                    f"execute remove operation on {operation.original_path}",
                    filename_manager.execute_operation,
                    operation,
                )

                if success and result:
                    execution_collector.add_success(operation.original_path)
                else:
                    execution_collector.add_error(
                        operation.original_path, error or Exception("Operation failed")
                    )

            # Report execution results
            if execution_collector.has_errors():
                console.print_error(
                    f"Failed to execute {execution_collector.get_error_count()} operations:"
                )
                for error_info in execution_collector.errors:
                    console.print_error(
                        f"  {error_info['filepath']}: {error_info['error']}"
                    )

            if execution_collector.get_success_count() > 0:
                console.print_success(
                    f"Successfully processed {execution_collector.get_success_count()} of {len(operations)} files."
                )

            # Combine both error collectors for final status
            total_errors = (
                error_collector.get_error_count()
                + execution_collector.get_error_count()
            )
            if total_errors > 0 and execution_collector.get_success_count() == 0:
                ctx.exit(1)

        # Show summary
        console.print_operation_summary(operations)

        if skipped_count > 0:
            console.print_info(
                f"Skipped {skipped_count} files with no CRC32 patterns found."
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
