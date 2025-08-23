"""Progress indication utilities for XenCRC operations."""

from typing import Optional, Callable, Any, Iterator, TypeVar
from pathlib import Path
import time
import concurrent.futures
from threading import Lock

from rich.progress import (
    Progress, 
    TaskID, 
    BarColumn, 
    TextColumn, 
    TimeRemainingColumn,
    SpinnerColumn,
    MofNCompleteColumn,
    TimeElapsedColumn
)
from rich.console import Console

T = TypeVar('T')


class ProgressManager:
    """Manager for progress indication during XenCRC operations."""
    
    def __init__(self, console: Optional[Console] = None):
        """Initialize progress manager.
        
        Args:
            console: Rich console instance, creates new one if None
        """
        self.console = console or Console()
        self._progress: Optional[Progress] = None
        self._current_task: Optional[TaskID] = None
    
    def create_file_progress(self, description: str = "Processing files") -> Progress:
        """Create progress bar for multi-file operations.
        
        Args:
            description: Description text for the progress bar
            
        Returns:
            Progress instance configured for file operations
        """
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            MofNCompleteColumn(),
            TextColumn("•"),
            TimeElapsedColumn(),
            TextColumn("•"),
            TimeRemainingColumn(),
            console=self.console
        )
    
    def create_crc_progress(self, description: str = "Calculating CRC32") -> Progress:
        """Create progress bar for CRC32 calculation operations.
        
        Args:
            description: Description text for the progress bar
            
        Returns:
            Progress instance configured for CRC32 operations
        """
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TextColumn("•"),
            TimeElapsedColumn(),
            console=self.console
        )
    
    def create_simple_spinner(self, description: str = "Processing") -> Progress:
        """Create simple spinner for indeterminate operations.
        
        Args:
            description: Description text for the spinner
            
        Returns:
            Progress instance with spinner only
        """
        return Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            TextColumn("•"),
            TimeElapsedColumn(),
            console=self.console
        )
    
    def track_files(
        self, 
        files: Iterator[T], 
        total: Optional[int] = None,
        description: str = "Processing files"
    ) -> Iterator[T]:
        """Track progress of file processing operations.
        
        Args:
            files: Iterator of files to process
            total: Total number of files (if known)
            description: Progress description
            
        Yields:
            Files from the iterator with progress tracking
        """
        with self.create_file_progress(description) as progress:
            task_id = progress.add_task(description, total=total)
            
            for file_item in files:
                yield file_item
                progress.advance(task_id, 1)
    
    def track_crc_calculation(
        self,
        file_path: Path,
        chunk_processor: Callable[[bytes], Any],
        chunk_size: int = 65536,
        description: Optional[str] = None
    ) -> Any:
        """Track progress of CRC32 calculation for a single file.
        
        Args:
            file_path: Path to file being processed
            chunk_processor: Function that processes file chunks
            chunk_size: Size of chunks to read
            description: Custom description, uses filename if None
            
        Returns:
            Result from chunk_processor
        """
        if description is None:
            description = f"Calculating CRC32: {file_path.name}"
        
        try:
            file_size = file_path.stat().st_size
        except (OSError, IOError):
            # If we can't get file size, use simple spinner
            with self.create_simple_spinner(description) as progress:
                progress.add_task(description)
                with open(file_path, 'rb') as f:
                    return chunk_processor(f.read())
        
        # Use progress bar with known file size
        with self.create_crc_progress(description) as progress:
            task_id = progress.add_task(description, total=file_size)
            
            result = None
            with open(file_path, 'rb') as f:
                while True:
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    
                    result = chunk_processor(chunk)
                    progress.advance(task_id, len(chunk))
            
            return result
    
    def with_spinner(
        self, 
        operation: Callable[[], T], 
        description: str = "Processing"
    ) -> T:
        """Execute operation with spinner indication.
        
        Args:
            operation: Function to execute
            description: Spinner description
            
        Returns:
            Result from operation
        """
        with self.create_simple_spinner(description) as progress:
            progress.add_task(description)
            return operation()
    
    def batch_operation(
        self,
        items: list[T],
        operation: Callable[[T], Any],
        description: str = "Processing items",
        show_item_names: bool = True,
        max_workers: Optional[int] = None
    ) -> list[Any]:
        """Execute batch operation with progress tracking.
        
        Args:
            items: List of items to process
            operation: Function to apply to each item
            description: Progress description
            show_item_names: Whether to show individual item names
            max_workers: Maximum number of parallel workers (None for sequential)
            
        Returns:
            List of results from operation
        """
        if max_workers is None or max_workers <= 1:
            # Sequential processing
            return self._batch_operation_sequential(items, operation, description, show_item_names)
        else:
            # Parallel processing
            return self._batch_operation_parallel(items, operation, description, show_item_names, max_workers)
    
    def _batch_operation_sequential(
        self,
        items: list[T],
        operation: Callable[[T], Any],
        description: str,
        show_item_names: bool
    ) -> list[Any]:
        """Execute batch operation sequentially with progress tracking."""
        results = []
        
        with self.create_file_progress(description) as progress:
            task_id = progress.add_task(description, total=len(items))
            
            for item in items:
                if show_item_names and hasattr(item, 'name'):
                    current_desc = f"{description}: {item.name}"
                    progress.update(task_id, description=current_desc)
                
                result = operation(item)
                results.append(result)
                progress.advance(task_id, 1)
        
        return results
    
    def _batch_operation_parallel(
        self,
        items: list[T],
        operation: Callable[[T], Any],
        description: str,
        show_item_names: bool,
        max_workers: int
    ) -> list[Any]:
        """Execute batch operation in parallel with progress tracking."""
        results = [None] * len(items)  # Pre-allocate to maintain order
        progress_lock = Lock()
        
        with self.create_file_progress(description) as progress:
            task_id = progress.add_task(description, total=len(items))
            
            def process_item_with_progress(item_index_pair):
                """Process item and update progress thread-safely."""
                index, item = item_index_pair
                
                # Update progress description if showing names
                if show_item_names and hasattr(item, 'name'):
                    with progress_lock:
                        current_desc = f"{description}: {item.name}"
                        progress.update(task_id, description=current_desc)
                
                # Process the item
                result = operation(item)
                
                # Update progress
                with progress_lock:
                    progress.advance(task_id, 1)
                
                return index, result
            
            # Use ThreadPoolExecutor for I/O bound operations (file processing)
            with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
                # Submit all tasks
                future_to_index = {
                    executor.submit(process_item_with_progress, (i, item)): i 
                    for i, item in enumerate(items)
                }
                
                # Collect results as they complete
                for future in concurrent.futures.as_completed(future_to_index):
                    index, result = future.result()
                    results[index] = result
        
        return results


class FileProgressTracker:
    """Specialized progress tracker for file operations."""
    
    def __init__(self, console: Optional[Console] = None):
        """Initialize file progress tracker.
        
        Args:
            console: Rich console instance
        """
        self.progress_manager = ProgressManager(console)
    
    def track_verification(
        self, 
        files: list[Path], 
        verify_func: Callable[[Path], Any],
        max_workers: Optional[int] = None
    ) -> list[Any]:
        """Track file verification progress.
        
        Args:
            files: List of files to verify
            verify_func: Function that verifies a single file
            max_workers: Maximum number of parallel workers (None for sequential)
            
        Returns:
            List of verification results
        """
        return self.progress_manager.batch_operation(
            files,
            verify_func,
            description="Verifying files",
            show_item_names=True,
            max_workers=max_workers
        )
    
    def track_crc_addition(
        self, 
        files: list[Path], 
        add_func: Callable[[Path], Any],
        max_workers: Optional[int] = None
    ) -> list[Any]:
        """Track CRC32 addition progress.
        
        Args:
            files: List of files to process
            add_func: Function that adds CRC32 to a file
            max_workers: Maximum number of parallel workers (None for sequential)
            
        Returns:
            List of operation results
        """
        return self.progress_manager.batch_operation(
            files,
            add_func,
            description="Adding CRC32 checksums",
            show_item_names=True,
            max_workers=max_workers
        )
    
    def track_crc_removal(
        self, 
        files: list[Path], 
        remove_func: Callable[[Path], Any],
        max_workers: Optional[int] = None
    ) -> list[Any]:
        """Track CRC32 removal progress.
        
        Args:
            files: List of files to process
            remove_func: Function that removes CRC32 from a file
            max_workers: Maximum number of parallel workers (None for sequential)
            
        Returns:
            List of operation results
        """
        return self.progress_manager.batch_operation(
            files,
            remove_func,
            description="Removing CRC32 checksums",
            show_item_names=True,
            max_workers=max_workers
        )
    
    def track_sfv_creation(
        self, 
        files: list[Path], 
        crc_func: Callable[[Path], str],
        max_workers: Optional[int] = None
    ) -> dict[Path, str]:
        """Track SFV file creation progress.
        
        Args:
            files: List of files to include in SFV
            crc_func: Function that calculates CRC32 for a file
            max_workers: Maximum number of parallel workers (None for sequential)
            
        Returns:
            Dictionary mapping files to their CRC32 values
        """
        results = self.progress_manager.batch_operation(
            files,
            crc_func,
            description="Creating SFV file",
            show_item_names=True,
            max_workers=max_workers
        )
        
        return dict(zip(files, results))


# Convenience functions for common progress patterns

def with_file_progress(
    files: list[Path], 
    operation: Callable[[Path], T],
    description: str = "Processing files",
    console: Optional[Console] = None,
    max_workers: Optional[int] = None
) -> list[T]:
    """Execute operation on files with progress indication.
    
    Args:
        files: List of files to process
        operation: Function to apply to each file
        description: Progress description
        console: Rich console instance
        max_workers: Maximum number of parallel workers (None for sequential)
        
    Returns:
        List of results from operation
    """
    tracker = FileProgressTracker(console)
    return tracker.progress_manager.batch_operation(
        files, operation, description, show_item_names=True, max_workers=max_workers
    )


def with_spinner(
    operation: Callable[[], T], 
    description: str = "Processing",
    console: Optional[Console] = None
) -> T:
    """Execute operation with spinner indication.
    
    Args:
        operation: Function to execute
        description: Spinner description
        console: Rich console instance
        
    Returns:
        Result from operation
    """
    manager = ProgressManager(console)
    return manager.with_spinner(operation, description)