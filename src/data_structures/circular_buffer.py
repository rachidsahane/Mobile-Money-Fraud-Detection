"""
Circular Buffer Implementation for Velocity Detection
Time Complexity: O(1) for insert, O(n) for time-window queries where n = buffer size
Space Complexity: O(n) where n = buffer size

Purpose: Track recent transaction history per account with fixed memory footprint
"""
from typing import Any, List, Optional
from datetime import datetime, timedelta
from collections import deque


class CircularBuffer:
    """
    Fixed-size circular buffer for velocity detection
    
    Properties:
    - Fixed capacity (default: 20 transactions per account)
    - Automatic overwrite of oldest entries
    - Fast time-window queries
    """
    
    def __init__(self, capacity: int = 20):
        """
        Initialize circular buffer
        
        Args:
            capacity: Maximum number of elements to store
        """
        self.capacity = capacity
        self.buffer = deque(maxlen=capacity)
    
    def add(self, item: Any) -> None:
        """
        Add an item to the buffer
        Time Complexity: O(1)
        
        Automatically removes oldest item if at capacity
        
        Args:
            item: Item to add (typically a transaction dictionary)
        """
        self.buffer.append(item)
    
    def get_all(self) -> List[Any]:
        """
        Get all items in the buffer
        Time Complexity: O(n)
        
        Returns:
            List of all items (oldest to newest)
        """
        return list(self.buffer)
    
    def get_within_window(self, window_minutes: int, current_time: Optional[datetime] = None) -> List[Any]:
        """
        Get all items within a time window
        Time Complexity: O(n) where n = buffer size
        
        Args:
            window_minutes: Time window in minutes
            current_time: Reference time (default: now)
            
        Returns:
            List of items within the time window
        """
        if current_time is None:
            current_time = datetime.now()
        
        cutoff_time = current_time - timedelta(minutes=window_minutes)
        
        # Filter items within window
        # Assumes each item has a 'timestamp' field
        result = []
        for item in self.buffer:
            if isinstance(item, dict) and 'timestamp' in item:
                if item['timestamp'] >= cutoff_time:
                    result.append(item)
            elif hasattr(item, 'timestamp'):
                if item.timestamp >= cutoff_time:
                    result.append(item)
        
        return result
    
    def count_within_window(self, window_minutes: int, current_time: Optional[datetime] = None) -> int:
        """
        Count items within a time window
        Time Complexity: O(n)
        
        Args:
            window_minutes: Time window in minutes
            current_time: Reference time
            
        Returns:
            Number of items in window
        """
        return len(self.get_within_window(window_minutes, current_time))
    
    def sum_amounts_within_window(self, window_minutes: int, current_time: Optional[datetime] = None) -> float:
        """
        Sum transaction amounts within a time window
        Time Complexity: O(n)
        
        Args:
            window_minutes: Time window in minutes
            current_time: Reference time
            
        Returns:
            Total amount in window
        """
        items = self.get_within_window(window_minutes, current_time)
        total = 0.0
        
        for item in items:
            if isinstance(item, dict) and 'amount' in item:
                total += item['amount']
            elif hasattr(item, 'amount'):
                total += item.amount
        
        return total
    
    def count_unique_recipients_in_window(self, window_minutes: int, current_time: Optional[datetime] = None) -> int:
        """
        Count unique recipients within a time window
        Time Complexity: O(n)
        
        Args:
            window_minutes: Time window in minutes
            current_time: Reference time
            
        Returns:
            Number of unique recipients
        """
        items = self.get_within_window(window_minutes, current_time)
        recipients = set()
        
        for item in items:
            if isinstance(item, dict) and 'recipient_id' in item:
                if item['recipient_id'] is not None:
                    recipients.add(item['recipient_id'])
            elif hasattr(item, 'recipient_id'):
                if item.recipient_id is not None:
                    recipients.add(item.recipient_id)
        
        return len(recipients)
    
    def filter_by_type(self, txn_type: str, window_minutes: Optional[int] = None, current_time: Optional[datetime] = None) -> List[Any]:
        """
        Filter transactions by type within optional time window
        Time Complexity: O(n)
        
        Args:
            txn_type: Transaction type to filter
            window_minutes: Optional time window
            current_time: Reference time
            
        Returns:
            Filtered list of transactions
        """
        if window_minutes is not None:
            items = self.get_within_window(window_minutes, current_time)
        else:
            items = self.get_all()
        
        result = []
        for item in items:
            item_type = None
            if isinstance(item, dict) and 'txn_type' in item:
                item_type = item['txn_type']
            elif hasattr(item, 'txn_type'):
                item_type = str(item.txn_type.value) if hasattr(item.txn_type, 'value') else str(item.txn_type)
            
            if item_type == txn_type:
                result.append(item)
        
        return result
    
    def is_full(self) -> bool:
        """Check if buffer is at capacity"""
        return len(self.buffer) >= self.capacity
    
    def is_empty(self) -> bool:
        """Check if buffer is empty"""
        return len(self.buffer) == 0
    
    def clear(self) -> None:
        """Clear all items from buffer"""
        self.buffer.clear()
    
    def __len__(self) -> int:
        """Return current number of items in buffer"""
        return len(self.buffer)
    
    def __repr__(self) -> str:
        return f"CircularBuffer(capacity={self.capacity}, size={len(self.buffer)})"


# Example usage and testing
if __name__ == "__main__":
    from datetime import datetime, timedelta
    
    # Create circular buffer
    cb = CircularBuffer(capacity=5)
    
    # Simulate transactions
    base_time = datetime.now()
    
    for i in range(7):  # Add more than capacity
        txn = {
            'timestamp': base_time - timedelta(minutes=i),
            'amount': 10000 + (i * 1000),
            'txn_type': 'SEND',
            'recipient_id': f'23767{i:06d}'
        }
        cb.add(txn)
        print(f"Added transaction {i+1}, buffer size: {len(cb)}")
    
    # Test time window queries
    print(f"\nTransactions in last 3 minutes: {cb.count_within_window(3, base_time)}")
    print(f"Total amount in last 5 minutes: {cb.sum_amounts_within_window(5, base_time)}")
    print(f"Unique recipients in last 10 minutes: {cb.count_unique_recipients_in_window(10, base_time)}")
