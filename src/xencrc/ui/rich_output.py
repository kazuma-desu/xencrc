"""Rich console output system for XenCRC."""

import sys
from contextlib import suppress
from typing import List
from typing import Optional

from rich import box
from rich.columns import Columns
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn
from rich.progress import Progress
from rich.progress import TextColumn
from rich.progress import TimeRemainingColumn
from rich.table import Table
from rich.text import Text

from ..core.models import FileOperation
from ..core.models import OperationType
from ..core.models import VerificationResult
from ..core.models import VerificationStatus


class RichConsole:
    """Rich console output manager for XenCRC operations."""

    def __init__(self, force_color: Optional[bool] = None, width: Optional[int] = None):
        """Initialize Rich console with optional color and width settings.

        Args:
            force_color: Force color output (True), disable color (False), or auto-detect (None)
            width: Console width override, None for auto-detection
        """
        # Determine color support
        if force_color is None:
            # Auto-detect color support
            use_color = (
                hasattr(sys.stdout, "isatty")
                and sys.stdout.isatty()
                and hasattr(sys.stderr, "isatty")
                and sys.stderr.isatty()
            )
        else:
            use_color = force_color

        self.console = Console(
            force_terminal=use_color,
            width=width,
            color_system="auto" if use_color else None,
        )

        # Color scheme
        self.colors = {
            "pass": "green",
            "fail": "red",
            "error": "yellow",
            "missing": "magenta",
            "info": "blue",
            "warning": "yellow",
            "muted": "dim white",
        }

    def print_verification_results(
        self,
        results: List[VerificationResult],
        show_passed: bool = True,
        quiet: bool = False,
        verbose: bool = False,
    ) -> None:
        """Display verification results in a formatted table.

        Args:
            results: List of verification results to display
            show_passed: Whether to show successful verifications
            quiet: Only show failures and summary
            verbose: Show detailed information
        """
        if not results:
            self.console.print("No files to verify.", style=self.colors["info"])
            return

        # Filter results based on display options
        display_results = self._filter_verification_results(
            results, show_passed=show_passed, quiet=quiet
        )

        # Create results table if we have results to show
        if display_results:
            table = Table(
                title="Verification Results",
                box=box.ROUNDED,
                show_header=True,
                header_style="bold",
            )

            table.add_column("File", style="white", no_wrap=False)
            table.add_column("Status", justify="center", width=8)

            if verbose:
                table.add_column("Expected", justify="center", width=10)
                table.add_column("Actual", justify="center", width=10)
                table.add_column("Details", style=self.colors["muted"])

            for result in display_results:
                # Format status with color
                status_text = Text(result.status.value.upper())
                status_text.stylize(self.colors.get(result.status.value, "white"))

                # Prepare row data
                row_data = [str(result.filepath), status_text]

                if verbose:
                    expected = result.expected_crc32 or "N/A"
                    actual = result.actual_crc32 or "N/A"
                    details = result.error_message or ""

                    row_data.extend([expected, actual, details])

                table.add_row(*row_data)

            self.console.print(table)

        # Always show summary unless completely quiet
        if not (quiet and not display_results):
            self.print_verification_summary(results)

    def print_file_operations(
        self, operations: List[FileOperation], dry_run: bool = False
    ) -> None:
        """Show file rename operations with before/after preview.

        Args:
            operations: List of file operations to display
            dry_run: Whether this is a dry-run preview
        """
        if not operations:
            self.console.print(
                "No file operations to perform.", style=self.colors["info"]
            )
            return

        # Create operations table
        title = "File Operations Preview" if dry_run else "File Operations"
        table = Table(
            title=title, box=box.ROUNDED, show_header=True, header_style="bold"
        )

        table.add_column("Operation", width=15)
        table.add_column("Original", style="white", no_wrap=False)
        table.add_column("→", justify="center", width=3, style=self.colors["muted"])
        table.add_column("New", style="green", no_wrap=False)
        table.add_column("Status", justify="center", width=10)

        for op in operations:
            # Determine status
            if op.is_noop:
                status = Text("NO CHANGE", style=self.colors["muted"])
            elif op.would_overwrite:
                status = Text("OVERWRITE", style=self.colors["warning"])
            elif dry_run:
                status = Text("PREVIEW", style=self.colors["info"])
            else:
                status = Text("READY", style=self.colors["pass"])

            table.add_row(
                op.operation_description,
                op.original_path.name,
                "→",
                op.new_path.name,
                status,
            )

        self.console.print(table)

        # Show dry-run notice
        if dry_run:
            notice = Panel(
                "This is a preview. Use without --dry-run to execute operations.",
                title="Dry Run Mode",
                border_style=self.colors["info"],
            )
            self.console.print(notice)

    def print_verification_summary(self, results: List[VerificationResult]) -> None:
        """Display verification summary statistics.

        Args:
            results: List of verification results to summarize
        """
        if not results:
            return

        # Count results by status
        counts = {
            VerificationStatus.PASS: 0,
            VerificationStatus.FAIL: 0,
            VerificationStatus.ERROR: 0,
            VerificationStatus.MISSING: 0,
        }

        for result in results:
            counts[result.status] += 1

        total = len(results)

        # Create summary panels
        panels = []

        # Passed files
        if counts[VerificationStatus.PASS] > 0:
            panels.append(
                Panel(
                    f"{counts[VerificationStatus.PASS]}",
                    title="Passed",
                    border_style=self.colors["pass"],
                )
            )

        # Failed files
        if counts[VerificationStatus.FAIL] > 0:
            panels.append(
                Panel(
                    f"{counts[VerificationStatus.FAIL]}",
                    title="Failed",
                    border_style=self.colors["fail"],
                )
            )

        # Error files
        if counts[VerificationStatus.ERROR] > 0:
            panels.append(
                Panel(
                    f"{counts[VerificationStatus.ERROR]}",
                    title="Errors",
                    border_style=self.colors["error"],
                )
            )

        # Missing files
        if counts[VerificationStatus.MISSING] > 0:
            panels.append(
                Panel(
                    f"{counts[VerificationStatus.MISSING]}",
                    title="Missing",
                    border_style=self.colors["missing"],
                )
            )

        # Total
        panels.append(
            Panel(f"{total}", title="Total", border_style=self.colors["info"])
        )

        if panels:
            self.console.print(Columns(panels, equal=True))

        # Overall status
        if counts[VerificationStatus.FAIL] > 0 or counts[VerificationStatus.ERROR] > 0:
            overall_status = Text("VERIFICATION FAILED", style=self.colors["fail"])
        elif counts[VerificationStatus.MISSING] > 0:
            overall_status = Text("SOME FILES MISSING", style=self.colors["warning"])
        else:
            overall_status = Text("ALL VERIFICATIONS PASSED", style=self.colors["pass"])

        self.console.print(f"\nOverall Status: {overall_status}")

    def create_progress_bar(self, total: int, description: str) -> Progress:
        """Create a Rich progress bar for long-running operations.

        Args:
            total: Total units of work for a default hidden task (metadata only)
            description: Description for the default hidden task (metadata only)

        Returns:
            Progress instance ready for use
        """
        progress = Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("({task.completed}/{task.total})"),
            TimeRemainingColumn(),
            console=self.console,
        )
        # Create a hidden task to carry provided metadata without affecting output
        # This makes parameters meaningful and avoids unused-parameter warnings.
        with suppress(Exception):
            progress.add_task(
                description=description,
                total=total if total > 0 else None,
                visible=False,
                start=False,
            )
        return progress

    def _filter_verification_results(
        self,
        results: List[VerificationResult],
        *,
        show_passed: bool,
        quiet: bool,
    ) -> List[VerificationResult]:
        """Return results filtered by display options.

        - quiet: only failures, errors, missing
        - not show_passed: hide PASS
        - otherwise: return as-is
        """
        if quiet:
            return [
                r
                for r in results
                if r.status
                in (
                    VerificationStatus.FAIL,
                    VerificationStatus.ERROR,
                    VerificationStatus.MISSING,
                )
            ]
        if not show_passed:
            return [r for r in results if r.status != VerificationStatus.PASS]
        return results

    def print_operation_summary(self, operations: List[FileOperation]) -> None:
        """Display file operation summary statistics.

        Args:
            operations: List of file operations to summarize
        """
        if not operations:
            return

        # Count operations by type
        add_count = sum(
            1 for op in operations if op.operation_type == OperationType.ADD_CRC32
        )
        remove_count = sum(
            1 for op in operations if op.operation_type == OperationType.REMOVE_CRC32
        )
        noop_count = sum(1 for op in operations if op.is_noop)
        overwrite_count = sum(1 for op in operations if op.would_overwrite)

        # Create summary table
        table = Table(
            title="Operation Summary",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold",
        )

        table.add_column("Operation Type", style="white")
        table.add_column("Count", justify="right", style=self.colors["info"])

        if add_count > 0:
            table.add_row("Add CRC32", str(add_count))
        if remove_count > 0:
            table.add_row("Remove CRC32", str(remove_count))
        if noop_count > 0:
            table.add_row("No Change", str(noop_count))
        if overwrite_count > 0:
            table.add_row("Would Overwrite", str(overwrite_count))

        table.add_row("Total", str(len(operations)), style="bold")

        self.console.print(table)

    def print_error(self, message: str, title: Optional[str] = None) -> None:
        """Print an error message with appropriate styling.

        Args:
            message: Error message to display
            title: Optional title for the error panel
        """
        if title:
            panel = Panel(message, title=title, border_style=self.colors["error"])
            self.console.print(panel)
        else:
            self.console.print(f"Error: {message}", style=self.colors["error"])

    def print_warning(self, message: str, title: Optional[str] = None) -> None:
        """Print a warning message with appropriate styling.

        Args:
            message: Warning message to display
            title: Optional title for the warning panel
        """
        if title:
            panel = Panel(message, title=title, border_style=self.colors["warning"])
            self.console.print(panel)
        else:
            self.console.print(f"Warning: {message}", style=self.colors["warning"])

    def print_info(self, message: str, title: Optional[str] = None) -> None:
        """Print an informational message with appropriate styling.

        Args:
            message: Info message to display
            title: Optional title for the info panel
        """
        if title:
            panel = Panel(message, title=title, border_style=self.colors["info"])
            self.console.print(panel)
        else:
            self.console.print(message, style=self.colors["info"])

    def print_success(self, message: str, title: Optional[str] = None) -> None:
        """Print a success message with appropriate styling.

        Args:
            message: Success message to display
            title: Optional title for the success panel
        """
        if title:
            panel = Panel(message, title=title, border_style=self.colors["pass"])
            self.console.print(panel)
        else:
            self.console.print(message, style=self.colors["pass"])

    def confirm_operations(self, operations: List[FileOperation]) -> bool:
        """Ask user to confirm file operations (for interactive mode).

        Args:
            operations: List of operations to confirm

        Returns:
            True if user confirms, False otherwise
        """
        if not operations:
            return True

        self.print_file_operations(operations, dry_run=True)

        try:
            response = self.console.input("\nProceed with these operations? [y/N]: ")
            return response.lower().strip() in ("y", "yes")
        except (KeyboardInterrupt, EOFError):
            return False

    def print_error_summary(self, error_collector) -> None:
        """Print a comprehensive error summary from an ErrorCollector.

        Args:
            error_collector: ErrorCollector instance with collected errors
        """
        if not error_collector.has_errors():
            return

        # Create error summary table
        table = Table(
            title=f"Error Summary - {error_collector.operation_name}",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold red",
        )

        table.add_column("File", style="white")
        table.add_column("Error", style=self.colors["error"])
        table.add_column("Type", style=self.colors["warning"])

        for error_info in error_collector.errors:
            table.add_row(
                error_info["filepath"],
                error_info["error"],
                error_info.get("error_type", "Unknown"),
            )

        self.console.print(table)

        # Print summary statistics
        self.print_info(f"Total errors: {error_collector.get_error_count()}")
        self.print_info(f"Successful operations: {error_collector.get_success_count()}")
        self.print_info(f"Total operations: {error_collector.get_total_count()}")

    def print_batch_error(self, batch_error) -> None:
        """Print a BatchOperationError or PartialOperationError in a formatted way.

        Args:
            batch_error: BatchOperationError or PartialOperationError instance
        """
        if hasattr(batch_error, "get_error_summary"):
            # BatchOperationError
            summary = batch_error.get_error_summary()
            self.console.print(
                Panel(
                    summary,
                    title="Batch Operation Failed",
                    border_style=self.colors["error"],
                )
            )
        elif hasattr(batch_error, "completed_items"):
            # PartialOperationError
            self.console.print(
                Panel(
                    str(batch_error),
                    title="Partial Operation Failure",
                    border_style=self.colors["warning"],
                )
            )

            if batch_error.completed_items:
                self.print_info(f"Completed: {', '.join(batch_error.completed_items)}")

            if batch_error.failed_items:
                self.print_error("Failed items:")
                for failed_item in batch_error.failed_items:
                    self.print_error(
                        f"  {failed_item['filepath']}: {failed_item['error']}"
                    )
        else:
            # Generic error
            self.print_error(str(batch_error))
