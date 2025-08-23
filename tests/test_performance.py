"""Performance tests for XenCRC operations."""

import pytest
import time
import psutil
import os
from pathlib import Path
from src.xencrc.core.crc32 import CRC32Calculator
from src.xencrc.core.filename import FilenameManager
from src.xencrc.core.sfv import SFVManager
from click.testing import CliRunner
from src.xencrc.cli.main import cli


class TestCRC32Performance:
    """Performance tests for CRC32 calculations."""

    @pytest.mark.slow
    def test_large_file_crc32_calculation(self, large_test_file, performance_timer):
        """Test CRC32 calculation performance on large files."""
        calculator = CRC32Calculator(chunk_size=64 * 1024)
        
        performance_timer.start()
        crc32 = calculator.calculate_file_crc32(large_test_file)
        performance_timer.stop()
        
        # Assertions
        assert len(crc32) == 8
        assert crc32.isalnum()
        
        # Performance expectations (adjust based on hardware)
        file_size_mb = large_test_file.stat().st_size / (1024 * 1024)
        throughput_mbps = file_size_mb / performance_timer.elapsed
        
        # Should achieve reasonable throughput (>10 MB/s on modern hardware)
        assert throughput_mbps > 5.0, f"Throughput too low: {throughput_mbps:.2f} MB/s"
        
        print(f"File size: {file_size_mb:.2f} MB")
        print(f"Processing time: {performance_timer.elapsed:.3f} seconds")
        print(f"Throughput: {throughput_mbps:.2f} MB/s")

    @pytest.mark.slow
    def test_chunk_size_performance(self, large_test_file):
        """Test different chunk sizes for optimal performance."""
        chunk_sizes = [4096, 16384, 65536, 262144, 1048576]  # 4KB to 1MB
        results = {}
        
        for chunk_size in chunk_sizes:
            calculator = CRC32Calculator(chunk_size=chunk_size)
            
            start_time = time.perf_counter()
            crc32 = calculator.calculate_file_crc32(large_test_file)
            end_time = time.perf_counter()
            
            elapsed = end_time - start_time
            results[chunk_size] = elapsed
            
            print(f"Chunk size {chunk_size:>7}: {elapsed:.3f}s")
        
        # All should produce same result
        calculator = CRC32Calculator()
        expected_crc = calculator.calculate_file_crc32(large_test_file)
        
        for chunk_size in chunk_sizes:
            calc = CRC32Calculator(chunk_size=chunk_size)
            assert calc.calculate_file_crc32(large_test_file) == expected_crc

    def test_memory_usage_large_files(self, large_test_file):
        """Test memory usage remains constant for large files."""
        process = psutil.Process(os.getpid())
        
        # Baseline memory
        initial_memory = process.memory_info().rss
        
        # Process large file
        calculator = CRC32Calculator(chunk_size=64 * 1024)
        crc32 = calculator.calculate_file_crc32(large_test_file)
        
        # Check memory after processing
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # Memory increase should be minimal (less than 5MB)
        assert memory_increase < 5 * 1024 * 1024, f"Memory increase too high: {memory_increase / 1024 / 1024:.2f} MB"
        
        print(f"Memory increase: {memory_increase / 1024:.2f} KB")


class TestBatchProcessingPerformance:
    """Performance tests for batch operations."""

    @pytest.mark.slow
    def test_many_small_files_performance(self, temp_dir, performance_timer):
        """Test performance with many small files."""
        num_files = 1000
        files = []
        
        # Create many small files
        for i in range(num_files):
            file_path = temp_dir / f"small_{i:04d}.txt"
            file_path.write_text(f"Small file content {i}")
            files.append(file_path)
        
        manager = FilenameManager()
        
        performance_timer.start()
        operations = []
        for file_path in files:
            op = manager.add_crc32_to_filename(file_path)
            operations.append(op)
        performance_timer.stop()
        
        # Performance expectations
        files_per_second = num_files / performance_timer.elapsed
        assert files_per_second > 50, f"Processing rate too low: {files_per_second:.2f} files/s"
        
        print(f"Processed {num_files} files in {performance_timer.elapsed:.3f}s")
        print(f"Rate: {files_per_second:.2f} files/second")

    @pytest.mark.slow
    def test_sfv_creation_performance(self, temp_dir, performance_timer):
        """Test SFV creation performance with many files."""
        num_files = 100
        files = []
        
        # Create test files
        for i in range(num_files):
            file_path = temp_dir / f"media_{i:03d}.mkv"
            file_path.write_text(f"Media file content {i}" * 100)  # Larger content
            files.append(file_path)
        
        manager = SFVManager()
        sfv_path = temp_dir / "performance.sfv"
        
        performance_timer.start()
        manager.create_sfv_file(files, sfv_path)
        performance_timer.stop()
        
        # Verify SFV was created correctly
        assert sfv_path.exists()
        sfv_content = sfv_path.read_text()
        assert len(sfv_content.splitlines()) >= num_files
        
        # Performance expectations
        files_per_second = num_files / performance_timer.elapsed
        print(f"Created SFV for {num_files} files in {performance_timer.elapsed:.3f}s")
        print(f"Rate: {files_per_second:.2f} files/second")

    @pytest.mark.slow
    def test_recursive_directory_performance(self, temp_dir, performance_timer):
        """Test performance of recursive directory processing."""
        # Create nested directory structure with many files
        num_dirs = 10
        files_per_dir = 20
        
        for dir_i in range(num_dirs):
            dir_path = temp_dir / f"dir_{dir_i:02d}"
            dir_path.mkdir()
            
            for file_i in range(files_per_dir):
                file_path = dir_path / f"file_{file_i:02d}.txt"
                file_path.write_text(f"Content for dir {dir_i}, file {file_i}")
        
        runner = CliRunner()
        
        performance_timer.start()
        result = runner.invoke(cli, [
            '--recursive',
            'edit', 'add',
            str(temp_dir / "*.txt"),
            '--dry-run'
        ])
        performance_timer.stop()
        
        assert result.exit_code == 0
        
        total_files = num_dirs * files_per_dir
        files_per_second = total_files / performance_timer.elapsed
        
        print(f"Processed {total_files} files recursively in {performance_timer.elapsed:.3f}s")
        print(f"Rate: {files_per_second:.2f} files/second")


class TestConcurrencyPerformance:
    """Performance tests for concurrent operations."""

    def test_concurrent_file_access(self, sample_files):
        """Test concurrent access to the same file."""
        import threading
        import concurrent.futures
        
        def calculate_crc32():
            calculator = CRC32Calculator()
            return calculator.calculate_file_crc32(sample_files['hello'])
        
        # Run multiple calculations concurrently
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            futures = [executor.submit(calculate_crc32) for _ in range(10)]
            results = [future.result() for future in futures]
        
        # All results should be identical
        assert all(result == results[0] for result in results)
        assert len(results[0]) == 8

    @pytest.mark.slow
    def test_parallel_processing_simulation(self, temp_dir, performance_timer):
        """Simulate parallel processing of multiple files."""
        import concurrent.futures
        
        num_files = 50
        files = []
        
        # Create test files
        for i in range(num_files):
            file_path = temp_dir / f"parallel_{i:03d}.txt"
            file_path.write_text(f"Parallel test content {i}" * 50)
            files.append(file_path)
        
        def process_file(file_path):
            calculator = CRC32Calculator()
            return calculator.calculate_file_crc32(file_path)
        
        # Sequential processing
        performance_timer.start()
        sequential_results = []
        for file_path in files:
            result = process_file(file_path)
            sequential_results.append(result)
        performance_timer.stop()
        sequential_time = performance_timer.elapsed
        
        # Parallel processing
        performance_timer.start()
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            parallel_results = list(executor.map(process_file, files))
        performance_timer.stop()
        parallel_time = performance_timer.elapsed
        
        # Results should be identical
        assert sequential_results == parallel_results
        
        # Parallel should be faster (or at least not significantly slower)
        speedup = sequential_time / parallel_time
        print(f"Sequential time: {sequential_time:.3f}s")
        print(f"Parallel time: {parallel_time:.3f}s")
        print(f"Speedup: {speedup:.2f}x")


class TestMemoryEfficiency:
    """Tests for memory efficiency."""

    def test_streaming_large_file(self, large_test_file):
        """Test streaming processing of large files."""
        process = psutil.Process(os.getpid())
        
        # Monitor memory during processing
        memory_samples = []
        
        def memory_monitor():
            while True:
                try:
                    memory_samples.append(process.memory_info().rss)
                    time.sleep(0.1)
                except:
                    break
        
        import threading
        monitor_thread = threading.Thread(target=memory_monitor, daemon=True)
        monitor_thread.start()
        
        # Process file
        calculator = CRC32Calculator(chunk_size=64 * 1024)
        crc32 = calculator.calculate_file_crc32(large_test_file)
        
        time.sleep(0.2)  # Let monitor collect final samples
        
        if memory_samples:
            max_memory = max(memory_samples)
            min_memory = min(memory_samples)
            memory_variation = max_memory - min_memory
            
            # Memory variation should be reasonable
            assert memory_variation < 50 * 1024 * 1024, f"Memory variation too high: {memory_variation / 1024 / 1024:.2f} MB"
            
            print(f"Memory variation: {memory_variation / 1024:.2f} KB")

    def test_batch_processing_memory(self, temp_dir):
        """Test memory usage during batch processing."""
        process = psutil.Process(os.getpid())
        initial_memory = process.memory_info().rss
        
        # Create and process many files
        files = []
        for i in range(200):
            file_path = temp_dir / f"batch_{i:03d}.txt"
            file_path.write_text(f"Batch content {i}" * 20)
            files.append(file_path)
        
        manager = FilenameManager()
        operations = []
        
        for file_path in files:
            op = manager.add_crc32_to_filename(file_path)
            operations.append(op)
        
        final_memory = process.memory_info().rss
        memory_increase = final_memory - initial_memory
        
        # Memory per file should be reasonable
        memory_per_file = memory_increase / len(files)
        assert memory_per_file < 10 * 1024, f"Memory per file too high: {memory_per_file:.2f} bytes"
        
        print(f"Total memory increase: {memory_increase / 1024:.2f} KB")
        print(f"Memory per file: {memory_per_file:.2f} bytes")


@pytest.mark.slow
class TestScalabilityLimits:
    """Test scalability limits and edge cases."""

    def test_very_large_file(self, temp_dir):
        """Test with very large file (if system allows)."""
        try:
            # Create a 100MB file
            very_large_file = temp_dir / "very_large.bin"
            chunk = b"X" * (1024 * 1024)  # 1MB chunk
            
            with very_large_file.open("wb") as f:
                for _ in range(100):  # 100MB total
                    f.write(chunk)
            
            calculator = CRC32Calculator(chunk_size=1024 * 1024)  # 1MB chunks
            
            start_time = time.perf_counter()
            crc32 = calculator.calculate_file_crc32(very_large_file)
            end_time = time.perf_counter()
            
            elapsed = end_time - start_time
            throughput = 100 / elapsed  # MB/s
            
            assert len(crc32) == 8
            print(f"100MB file processed in {elapsed:.3f}s ({throughput:.2f} MB/s)")
            
        except OSError as e:
            pytest.skip(f"Cannot create very large file: {e}")

    def test_maximum_files_in_directory(self, temp_dir):
        """Test with maximum reasonable number of files."""
        try:
            max_files = 5000
            files = []
            
            # Create many files
            for i in range(max_files):
                file_path = temp_dir / f"max_{i:05d}.txt"
                file_path.write_text(f"File {i}")
                files.append(file_path)
                
                # Check if we're hitting filesystem limits
                if i % 1000 == 0 and i > 0:
                    print(f"Created {i} files...")
            
            # Test batch processing
            manager = FilenameManager()
            
            start_time = time.perf_counter()
            operations = []
            for file_path in files[:100]:  # Test subset for time
                op = manager.add_crc32_to_filename(file_path)
                operations.append(op)
            end_time = time.perf_counter()
            
            elapsed = end_time - start_time
            rate = 100 / elapsed
            
            print(f"Processed 100 files in {elapsed:.3f}s ({rate:.2f} files/s)")
            
        except OSError as e:
            pytest.skip(f"Cannot create maximum files: {e}")