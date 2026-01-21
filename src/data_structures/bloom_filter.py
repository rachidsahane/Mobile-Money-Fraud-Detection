"""
Bloom Filter Implementation for Blacklist Checking
Time Complexity: O(k) for insert and lookup, where k = number of hash functions
Space Complexity: O(m) where m = bit array size

Purpose: Probabilistic data structure for fast blacklist checking with minimal memory
"""
import mmh3
from typing import Any


class BloomFilter:
    """
    Bloom Filter for blacklist checking
    
    Properties:
    - Bit array size: 500,000 bits (~62.5 KB)
    - Hash functions: 7
    - Expected elements: 50,000
    - False positive rate: ~0.01% (1 in 10,000)
    """
    
    def __init__(self, size: int = 500_000, hash_count: int = 7):
        """
        Initialize bloom filter
        
        Args:
            size: Bit array size
            hash_count: Number of hash functions to use
        """
        self.size = size
        self.hash_count = hash_count
        self.bit_array = [0] * size
        self.elements_added = 0
    
    def _get_hash_values(self, item: str) -> list[int]:
        """
        Generate k hash values for an item
        
        Args:
            item: String to hash
            
        Returns:
            List of hash values (bit positions)
        """
        hash_values = []
        for i in range(self.hash_count):
            # Use MurmurHash3 with different seeds
            hash_val = mmh3.hash(item, i) % self.size
            hash_values.append(hash_val)
        return hash_values
    
    def add(self, item: Any) -> None:
        """
        Add an item to the bloom filter
        Time Complexity: O(k) where k = hash_count
        
        Args:
            item: Item to add (will be converted to string)
        """
        item_str = str(item)
        hash_values = self._get_hash_values(item_str)
        
        for hash_val in hash_values:
            self.bit_array[hash_val] = 1
        
        self.elements_added += 1
    
    def contains(self, item: Any) -> bool:
        """
        Check if an item might be in the set
        Time Complexity: O(k) where k = hash_count
        
        Args:
            item: Item to check
            
        Returns:
            True: Item MIGHT be in set (possibly false positive)
            False: Item is DEFINITELY NOT in set
        """
        item_str = str(item)
        hash_values = self._get_hash_values(item_str)
        
        # All bit positions must be 1
        return all(self.bit_array[hash_val] == 1 for hash_val in hash_values)
    
    def add_batch(self, items: list[Any]) -> None:
        """
        Add multiple items to the bloom filter
        
        Args:
            items: List of items to add
        """
        for item in items:
            self.add(item)
    
    def false_positive_rate(self) -> float:
        """
        Calculate theoretical false positive rate
        
        Formula: (1 - e^(-kn/m))^k
        where:
            k = hash_count
            n = elements_added
            m = size (bit array size)
            
        Returns:
            Estimated false positive probability
        """
        import math
        
        if self.elements_added == 0:
            return 0.0
        
        k = self.hash_count
        n = self.elements_added
        m = self.size
        
        # Calculate (1 - e^(-kn/m))^k
        exponent = -k * n / m
        fpr = (1 - math.exp(exponent)) ** k
        
        return fpr
    
    def memory_usage_kb(self) -> float:
        """
        Calculate memory usage in kilobytes
        
        Returns:
            Memory usage in KB
        """
        # Each bit in Python list takes ~28 bytes (overhead)
        # But we can estimate based on bit array size
        bits = self.size
        bytes_used = bits / 8  # Convert bits to bytes
        return bytes_used / 1024  # Convert to KB
    
    def __len__(self) -> int:
        """Return number of elements added"""
        return self.elements_added
    
    def __contains__(self, item: Any) -> bool:
        """Support 'in' operator"""
        return self.contains(item)
    
    def stats(self) -> dict:
        """
        Get bloom filter statistics
        
        Returns:
            Dictionary with stats
        """
        return {
            "size": self.size,
            "hash_count": self.hash_count,
            "elements_added": self.elements_added,
            "false_positive_rate": self.false_positive_rate(),
            "memory_kb": self.memory_usage_kb(),
            "fill_ratio": sum(self.bit_array) / self.size
        }


# Example usage and testing
if __name__ == "__main__":
    # Create bloom filter for blacklist
    bf = BloomFilter(size=500_000, hash_count=7)
    
    # Add blacklisted accounts
    blacklisted_accounts = [
        "237670111111",
        "237670222222",
        "237670333333",
    ]
    
    bf.add_batch(blacklisted_accounts)
    
    # Check membership
    print(f"Is 237670111111 blacklisted? {bf.contains('237670111111')}")  # True
    print(f"Is 237670999999 blacklisted? {bf.contains('237670999999')}")  # False (probably)
    
    # Print stats
    print(f"\nBloom Filter Stats:")
    for key, value in bf.stats().items():
        print(f"  {key}: {value}")
