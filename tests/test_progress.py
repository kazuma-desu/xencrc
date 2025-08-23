"""Tests for progress indication utilities."""

import pytest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from typing import Any

from rich.console import Console
from rich.progress import Progress

from src.xencrc.ui.progress import (
    ProgressManager, 
    FileProgressTracker,
    with_file_progress,
    with_spinner
)


class TestProgressManager:
    """Test cases for ProgressManager class."""
    
    @pytest.fixture
    def manager(self):
        """Create a ProgressManager instance for testing."""
        return ProgressManager()
    
    @pytest.fixture
    def mock_console(self):
        """Create a mock console for testing."""
        return Mock(spec=Console)
    
    def test_init_default(self, manager):
        """Test ProgressManager initialization with defaults."""
        assert manager.console is not None
        assert isinstance(manager.console, Console)
        assert manager._progress is None
        assert manager._current_task is None
    
    def test_init_with_console(self, mock_console):
        """Test ProgressManager initialization with custom console."""
        manager = ProgressManager(mock_console)
        assert manager.console is mock_console
    
    def test_create_file_progress(self, manager):
        """Test creating file progress bar."""
        progress = manager.create_file_progress("Test files")
        assert isinstance(progress, Progress)
        assert progress.console == manager.console
    
    def test_create_crc_progress(self, manager):
        """Test creating CRC32 progress bar."""
        progress = manager.create_crc_progress("Test CRC")
        assert isinstance(progress, Progress)
        assert progress.console == manager.console
    
    def test_create_simple_spinner(self, manager):
        """Test creating simple spinner."""
        progress = manager.create_simple_spinner("Test spinner")
        assert isinstance(progress, Progress)
        assert progress.console == manager.console
    
    def test_track_files(self, manager):
        """Test tracking file processing progress."""
        test_files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        
        # Convert to list to consume the iterator
        tracked_files = list(manager.track_files(iter(test_files), total=3, description="Test"))
        
        assert tracked_files == test_files
    
    def test_track_files_no_total(self, manager):
        """Test tracking files without known total."""
        test_files = [Path("file1.txt"), Path("file2.txt")]
        
        tracked_files = list(manager.track_files(iter(test_files), description="Test"))
        
        assert tracked_files == test_files
    
    @patch('builtins.open')
    @patch.object(Path, 'stat')
    def test_track_crc_calculation_with_size(self, mock_stat, mock_open, manager):
        """Test tracking CRC calculation with known file size."""
        # Mock file size
        mock_stat_result = Mock()
        mock_stat_result.st_size = 1000
        mock_stat.return_value = mock_stat_result
        
        # Mock file content
        mock_file = Mock()
        mock_file.read.side_effect = [b'chunk1', b'chunk2', b'']
        mock_open.return_value.__enter__.return_value = mock_file
        
        # Mock chunk processor
        chunk_processor = Mock(return_value="processed")
        
        file_path = Path("test.txt")
        result = manager.track_crc_calculation(file_path, chunk_processor)
        
        assert result == "processed"
        mock_stat.assert_called_once()
        mock_open.assert_called_once_with(file_path, 'rb')
    
    @patch('builtins.open')
    @patch.object(Path, 'stat')
    def test_track_crc_calculation_no_size(self, mock_stat, mock_open, manager):
        """Test tracking CRC calculation when file size unavailable."""
        # Mock stat to raise exception
        mock_stat.side_effect = OSError("Cannot stat file")
        
        # Mock file content
        mock_file = Mock()
        mock_file.read.return_value = b'content'
        mock_open.return_value.__enter__.return_value = mock_file
        
        # Mock chunk processor
        chunk_processor = Mock(return_value="processed")
        
        file_path = Path("test.txt")
        result = manager.track_crc_calculation(file_path, chunk_processor)
        
        assert result == "processed"
        mock_stat.assert_called_once()
        mock_open.assert_called_once_with(file_path, 'rb')
    
    def test_with_spinner(self, manager):
        """Test executing operation with spinner."""
        operation = Mock(return_value="result")
        
        result = manager.with_spinner(operation, "Test operation")
        
        assert result == "result"
        operation.assert_called_once()
    
    def test_batch_operation(self, manager):
        """Test batch operation with progress tracking."""
        items = ["item1", "item2", "item3"]
        operation = Mock(side_effect=lambda x: f"processed_{x}")
        
        results = manager.batch_operation(items, operation, "Test batch")
        
        assert results == ["processed_item1", "processed_item2", "processed_item3"]
        assert operation.call_count == 3
    
    def test_batch_operation_with_names(self, manager):
        """Test batch operation showing item names."""
        # Create mock items with name attribute properly set
        items = []
        for filename in ["file1.txt", "file2.txt"]:
            item = Mock()
            item.name = filename
            items.append(item)
        
        operation = Mock(return_value="result")
        
        results = manager.batch_operation(items, operation, "Test", show_item_names=True)
        
        assert len(results) == 2
        assert all(r == "result" for r in results)
    
    def test_batch_operation_parallel(self, manager):
        """Test batch operation with parallel processing."""
        items = ["item1", "item2", "item3", "item4"]
        operation = Mock(side_effect=lambda x: f"processed_{x}")
        
        results = manager.batch_operation(items, operation, "Test parallel", max_workers=2)
        
        # Results should be in the same order as input
        expected = ["processed_item1", "processed_item2", "processed_item3", "processed_item4"]
        assert results == expected
        assert operation.call_count == 4
    
    def test_batch_operation_parallel_with_names(self, manager):
        """Test parallel batch operation showing item names."""
        # Create mock items with name attribute properly set
        items = []
        for filename in ["file1.txt", "file2.txt", "file3.txt"]:
            item = Mock()
            item.name = filename
            items.append(item)
        
        operation = Mock(side_effect=lambda x: f"result_{x.name}")
        
        results = manager.batch_operation(items, operation, "Test parallel", 
                                        show_item_names=True, max_workers=2)
        
        expected = ["result_file1.txt", "result_file2.txt", "result_file3.txt"]
        assert results == expected
        assert operation.call_count == 3
    
    def test_batch_operation_sequential_fallback(self, manager):
        """Test that max_workers=1 falls back to sequential processing."""
        items = ["item1", "item2"]
        operation = Mock(side_effect=lambda x: f"processed_{x}")
        
        results = manager.batch_operation(items, operation, "Test sequential", max_workers=1)
        
        assert results == ["processed_item1", "processed_item2"]
        assert operation.call_count == 2


class TestFileProgressTracker:
    """Test cases for FileProgressTracker class."""
    
    @pytest.fixture
    def tracker(self):
        """Create a FileProgressTracker instance for testing."""
        return FileProgressTracker()
    
    @pytest.fixture
    def mock_console(self):
        """Create a mock console for testing."""
        return Mock(spec=Console)
    
    def test_init_default(self, tracker):
        """Test FileProgressTracker initialization with defaults."""
        assert tracker.progress_manager is not None
        assert isinstance(tracker.progress_manager, ProgressManager)
    
    def test_init_with_console(self, mock_console):
        """Test FileProgressTracker initialization with custom console."""
        tracker = FileProgressTracker(mock_console)
        assert tracker.progress_manager.console is mock_console
    
    def test_track_verification(self, tracker):
        """Test tracking file verification progress."""
        files = [Path("file1.txt"), Path("file2.txt")]
        verify_func = Mock(side_effect=lambda f: f"verified_{f.name}")
        
        results = tracker.track_verification(files, verify_func)
        
        assert results == ["verified_file1.txt", "verified_file2.txt"]
        assert verify_func.call_count == 2
    
    def test_track_verification_parallel(self, tracker):
        """Test tracking file verification progress with parallel processing."""
        files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        verify_func = Mock(side_effect=lambda f: f"verified_{f.name}")
        
        results = tracker.track_verification(files, verify_func, max_workers=2)
        
        # Results should be in the same order as input files
        expected = ["verified_file1.txt", "verified_file2.txt", "verified_file3.txt"]
        assert results == expected
        assert verify_func.call_count == 3
    
    def test_track_crc_addition(self, tracker):
        """Test tracking CRC32 addition progress."""
        files = [Path("file1.txt"), Path("file2.txt")]
        add_func = Mock(side_effect=lambda f: f"added_{f.name}")
        
        results = tracker.track_crc_addition(files, add_func)
        
        assert results == ["added_file1.txt", "added_file2.txt"]
        assert add_func.call_count == 2
    
    def test_track_crc_addition_parallel(self, tracker):
        """Test tracking CRC32 addition progress with parallel processing."""
        files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        add_func = Mock(side_effect=lambda f: f"added_{f.name}")
        
        results = tracker.track_crc_addition(files, add_func, max_workers=2)
        
        expected = ["added_file1.txt", "added_file2.txt", "added_file3.txt"]
        assert results == expected
        assert add_func.call_count == 3
    
    def test_track_crc_removal(self, tracker):
        """Test tracking CRC32 removal progress."""
        files = [Path("file1.txt"), Path("file2.txt")]
        remove_func = Mock(side_effect=lambda f: f"removed_{f.name}")
        
        results = tracker.track_crc_removal(files, remove_func)
        
        assert results == ["removed_file1.txt", "removed_file2.txt"]
        assert remove_func.call_count == 2
    
    def test_track_crc_removal_parallel(self, tracker):
        """Test tracking CRC32 removal progress with parallel processing."""
        files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        remove_func = Mock(side_effect=lambda f: f"removed_{f.name}")
        
        results = tracker.track_crc_removal(files, remove_func, max_workers=2)
        
        expected = ["removed_file1.txt", "removed_file2.txt", "removed_file3.txt"]
        assert results == expected
        assert remove_func.call_count == 3
    
    def test_track_sfv_creation(self, tracker):
        """Test tracking SFV file creation progress."""
        files = [Path("file1.txt"), Path("file2.txt")]
        crc_func = Mock(side_effect=lambda f: f"CRC_{f.name}")
        
        results = tracker.track_sfv_creation(files, crc_func)
        
        expected = {
            Path("file1.txt"): "CRC_file1.txt",
            Path("file2.txt"): "CRC_file2.txt"
        }
        assert results == expected
        assert crc_func.call_count == 2
    
    def test_track_sfv_creation_parallel(self, tracker):
        """Test tracking SFV file creation progress with parallel processing."""
        files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        crc_func = Mock(side_effect=lambda f: f"CRC_{f.name}")
        
        results = tracker.track_sfv_creation(files, crc_func, max_workers=2)
        
        expected = {
            Path("file1.txt"): "CRC_file1.txt",
            Path("file2.txt"): "CRC_file2.txt",
            Path("file3.txt"): "CRC_file3.txt"
        }
        assert results == expected
        assert crc_func.call_count == 3


class TestConvenienceFunctions:
    """Test cases for convenience functions."""
    
    def test_with_file_progress(self):
        """Test with_file_progress convenience function."""
        files = [Path("file1.txt"), Path("file2.txt")]
        operation = Mock(side_effect=lambda f: f"processed_{f.name}")
        
        results = with_file_progress(files, operation, "Test files")
        
        assert results == ["processed_file1.txt", "processed_file2.txt"]
        assert operation.call_count == 2
    
    def test_with_file_progress_parallel(self):
        """Test with_file_progress convenience function with parallel processing."""
        files = [Path("file1.txt"), Path("file2.txt"), Path("file3.txt")]
        operation = Mock(side_effect=lambda f: f"processed_{f.name}")
        
        results = with_file_progress(files, operation, "Test files", max_workers=2)
        
        expected = ["processed_file1.txt", "processed_file2.txt", "processed_file3.txt"]
        assert results == expected
        assert operation.call_count == 3
    
    def test_with_spinner_function(self):
        """Test with_spinner convenience function."""
        operation = Mock(return_value="spinner_result")
        
        result = with_spinner(operation, "Test spinner")
        
        assert result == "spinner_result"
        operation.assert_called_once()


class TestProgressIntegration:
    """Integration tests for progress components."""
    
    def test_progress_manager_real_usage(self):
        """Test ProgressManager with real Rich components."""
        manager = ProgressManager()
        
        # Test that progress bars can be created and used
        file_progress = manager.create_file_progress("Test")
        crc_progress = manager.create_crc_progress("Test")
        spinner = manager.create_simple_spinner("Test")
        
        # Should be able to use them in context managers
        with file_progress as fp:
            task_id = fp.add_task("Test task", total=10)
            fp.advance(task_id, 5)
        
        with crc_progress as cp:
            task_id = cp.add_task("CRC task", total=100)
            cp.advance(task_id, 50)
        
        with spinner as sp:
            task_id = sp.add_task("Spinner task")
            # Spinners don't need advancement
    
    def test_file_tracker_real_usage(self):
        """Test FileProgressTracker with real operations."""
        tracker = FileProgressTracker()
        
        # Test with simple operations
        files = [Path("test1.txt"), Path("test2.txt")]
        
        def mock_verify(file_path: Path) -> str:
            return f"verified_{file_path.name}"
        
        def mock_add_crc(file_path: Path) -> str:
            return f"added_crc_{file_path.name}"
        
        def mock_remove_crc(file_path: Path) -> str:
            return f"removed_crc_{file_path.name}"
        
        def mock_calculate_crc(file_path: Path) -> str:
            return f"ABCD1234"
        
        # Test all tracking methods
        verify_results = tracker.track_verification(files, mock_verify)
        add_results = tracker.track_crc_addition(files, mock_add_crc)
        remove_results = tracker.track_crc_removal(files, mock_remove_crc)
        sfv_results = tracker.track_sfv_creation(files, mock_calculate_crc)
        
        assert len(verify_results) == 2
        assert len(add_results) == 2
        assert len(remove_results) == 2
        assert len(sfv_results) == 2
        assert isinstance(sfv_results, dict)
    
    def test_progress_with_empty_lists(self):
        """Test progress tracking with empty file lists."""
        tracker = FileProgressTracker()
        
        # Should handle empty lists gracefully
        verify_results = tracker.track_verification([], lambda x: x)
        add_results = tracker.track_crc_addition([], lambda x: x)
        remove_results = tracker.track_crc_removal([], lambda x: x)
        sfv_results = tracker.track_sfv_creation([], lambda x: x)
        
        assert verify_results == []
        assert add_results == []
        assert remove_results == []
        assert sfv_results == {}
    
    def test_progress_error_handling(self):
        """Test progress tracking with operations that raise exceptions."""
        tracker = FileProgressTracker()
        files = [Path("test.txt")]
        
        def failing_operation(file_path: Path) -> str:
            raise ValueError("Test error")
        
        # Should propagate exceptions
        with pytest.raises(ValueError, match="Test error"):
            tracker.track_verification(files, failing_operation)
    
    def test_parallel_progress_error_handling(self):
        """Test parallel progress tracking with operations that raise exceptions."""
        tracker = FileProgressTracker()
        files = [Path("test1.txt"), Path("test2.txt")]
        
        def failing_operation(file_path: Path) -> str:
            if "test1" in str(file_path):
                raise ValueError("Test error")
            return f"processed_{file_path.name}"
        
        # Should propagate exceptions from parallel execution
        with pytest.raises(ValueError, match="Test error"):
            tracker.track_verification(files, failing_operation, max_workers=2)
    
    def test_parallel_progress_thread_safety(self):
        """Test that parallel progress tracking maintains thread safety."""
        import time
        import threading
        
        tracker = FileProgressTracker()
        files = [Path(f"file{i}.txt") for i in range(10)]
        results_order = []
        lock = threading.Lock()
        
        def slow_operation(file_path: Path) -> str:
            # Simulate some processing time
            time.sleep(0.01)
            with lock:
                results_order.append(file_path.name)
            return f"processed_{file_path.name}"
        
        results = tracker.track_verification(files, slow_operation, max_workers=3)
        
        # Results should maintain input order despite parallel execution
        expected = [f"processed_file{i}.txt" for i in range(10)]
        assert results == expected
        
        # All files should have been processed
        assert len(results_order) == 10