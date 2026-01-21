"""
Transaction Queue Implementation for Async Processing
Time Complexity: O(1) for enqueue and dequeue
Space Complexity: O(n) where n = queue capacity

Purpose: Buffer incoming transactions to prevent system blocking under load
"""
from queue import Queue, Full, Empty
from typing import Optional, Any
import threading


class TransactionQueue:
    """
    FIFO queue for async transaction processing
    
    Properties:
    - Fixed capacity (default: 100,000)
    - Thread-safe operations
    - Overflow handling
    """
    
    def __init__(self, capacity: int = 100_000):
        """
        Initialize transaction queue
        
        Args:
            capacity: Maximum queue size
        """
        self.capacity = capacity
        self.queue = Queue(maxsize=capacity)
        self.enqueue_count = 0
        self.dequeue_count = 0
        self.overflow_count = 0
        self.lock = threading.Lock()
    
    def enqueue(self, transaction: Any, block: bool = False, timeout: Optional[float] = None) -> bool:
        """
        Add transaction to queue
        Time Complexity: O(1)
        
        Args:
            transaction: Transaction object to enqueue
            block: Whether to block if queue is full
            timeout: Timeout in seconds if blocking
            
        Returns:
            True if enqueued successfully, False if queue is full
        """
        try:
            self.queue.put(transaction, block=block, timeout=timeout)
            with self.lock:
                self.enqueue_count += 1
            return True
        except Full:
            with self.lock:
                self.overflow_count += 1
            return False
    
    def dequeue(self, block: bool = True, timeout: Optional[float] = None) -> Optional[Any]:
        """
        Remove and return transaction from queue
        Time Complexity: O(1)
        
        Args:
            block: Whether to block if queue is empty
            timeout: Timeout in seconds if blocking
            
        Returns:
            Transaction object, or None if queue is empty and not blocking
        """
        try:
            transaction = self.queue.get(block=block, timeout=timeout)
            with self.lock:
                self.dequeue_count += 1
            return transaction
        except Empty:
            return None
    
    def size(self) -> int:
        """
        Get current queue size
        
        Returns:
            Number of items in queue
        """
        return self.queue.qsize()
    
    def is_empty(self) -> bool:
        """Check if queue is empty"""
        return self.queue.empty()
    
    def is_full(self) -> bool:
        """Check if queue is full"""
        return self.queue.full()
    
    def is_near_capacity(self, threshold: float = 0.8) -> bool:
        """
        Check if queue is near capacity
        
        Args:
            threshold: Percentage of capacity (0.0 to 1.0)
            
        Returns:
            True if queue size > threshold * capacity
        """
        return self.size() > (self.capacity * threshold)
    
    def clear(self) -> int:
        """
        Clear all items from queue
        
        Returns:
            Number of items cleared
        """
        count = 0
        while not self.is_empty():
            try:
                self.queue.get_nowait()
                count += 1
            except Empty:
                break
        return count
    
    def stats(self) -> dict:
        """
        Get queue statistics
        
        Returns:
            Dictionary with queue stats
        """
        with self.lock:
            return {
                "capacity": self.capacity,
                "current_size": self.size(),
                "enqueue_count": self.enqueue_count,
                "dequeue_count": self.dequeue_count,
                "overflow_count": self.overflow_count,
                "utilization": self.size() / self.capacity if self.capacity > 0 else 0,
                "is_full": self.is_full(),
                "is_empty": self.is_empty()
            }
    
    def __len__(self) -> int:
        """Return current queue size"""
        return self.size()
    
    def __repr__(self) -> str:
        return f"TransactionQueue(capacity={self.capacity}, size={self.size()})"


# Example usage and testing
if __name__ == "__main__":
    import time
    from threading import Thread
    
    # Create queue
    txn_queue = TransactionQueue(capacity=10)
    
    print("Testing TransactionQueue:")
    print(f"Initial state: {txn_queue}")
    
    # Enqueue transactions
    for i in range(5):
        txn = {"txn_id": f"TXN_{i:04d}", "amount": 1000 * (i + 1)}
        success = txn_queue.enqueue(txn)
        print(f"Enqueued TXN_{i:04d}: {success}")
    
    print(f"\nAfter enqueuing 5 transactions: {txn_queue}")
    
    # Dequeue transactions
    for i in range(3):
        txn = txn_queue.dequeue()
        if txn:
            print(f"Dequeued: {txn['txn_id']}")
    
    print(f"\nAfter dequeuing 3 transactions: {txn_queue}")
    
    # Test overflow
    print("\nTesting overflow:")
    for i in range(15):
        txn = {"txn_id": f"TXN_OVERFLOW_{i:04d}"}
        success = txn_queue.enqueue(txn)
        if not success:
            print(f"  Overflow at transaction {i} (queue full)")
    
    # Print final stats
    print(f"\nFinal Stats:")
    for key, value in txn_queue.stats().items():
        print(f"  {key}: {value}")
