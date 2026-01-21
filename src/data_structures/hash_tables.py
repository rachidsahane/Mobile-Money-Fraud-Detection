"""
Hash Tables Implementation for Profile Management
Time Complexity: O(1) average for insert, lookup, update, delete
Space Complexity: O(n) where n = number of entries

Purpose: Fast lookup of account profiles, device mappings, and risk scores
"""
from typing import Dict, Optional, List, Any
from datetime import datetime
import sys
from pathlib import Path

# Add src to path
sys.path.append(str(Path(__file__).parent.parent))
from models import AccountProfile, DeviceInfo


class AccountProfileTable:
    """
    Hash table for account profiles
    
    Stores account metadata:
    - Account creation date
    - Typical behavior patterns
    - Risk score
    - Device history
    - Location history
    """
    
    def __init__(self, initial_capacity: int = 100_000):
        """
        Initialize account profile hash table
        
        Args:
            initial_capacity: Expected number of accounts
        """
        self.profiles: Dict[str, AccountProfile] = {}
        self.initial_capacity = initial_capacity
    
    def add_or_update(self, user_id: str, profile: AccountProfile) -> None:
        """
        Add or update account profile
        Time Complexity: O(1) average
        
        Args:
            user_id: User identifier
            profile: Account profile object
        """
        self.profiles[user_id] = profile
    
    def get(self, user_id: str) -> Optional[AccountProfile]:
        """
        Get account profile
        Time Complexity: O(1) average
        
        Args:
            user_id: User identifier
            
        Returns:
            AccountProfile if exists, None otherwise
        """
        return self.profiles.get(user_id)
    
    def exists(self, user_id: str) -> bool:
        """
        Check if account exists
        Time Complexity: O(1) average
        
        Args:
            user_id: User identifier
            
        Returns:
            True if account exists
        """
        return user_id in self.profiles
    
    def update_risk_score(self, user_id: str, new_score: int) -> bool:
        """
        Update account risk score
        Time Complexity: O(1) average
        
        Args:
            user_id: User identifier
            new_score: New risk score
            
        Returns:
            True if updated, False if account not found
        """
        if user_id in self.profiles:
            self.profiles[user_id].risk_score = new_score
            return True
        return False
    
    def add_device_to_history(self, user_id: str, device_id: str) -> bool:
        """
        Add device to user's device history
        Time Complexity: O(1) average
        
        Args:
            user_id: User identifier
            device_id: Device identifier
            
        Returns:
            True if added, False if account not found
        """
        if user_id in self.profiles:
            if device_id not in self.profiles[user_id].device_history:
                self.profiles[user_id].device_history.append(device_id)
            return True
        return False
    
    def is_new_device(self, user_id: str, device_id: str) -> bool:
        """
        Check if device is new for this user
        Time Complexity: O(d) where d = number of devices (typically 1-3)
        
        Args:
            user_id: User identifier
            device_id: Device identifier
            
        Returns:
            True if device is new
        """
        profile = self.get(user_id)
        if profile is None:
            return True  # New account, all devices are new
        return device_id not in profile.device_history
    
    def __len__(self) -> int:
        """Return number of accounts"""
        return len(self.profiles)
    
    def __contains__(self, user_id: str) -> bool:
        """Support 'in' operator"""
        return user_id in self.profiles


class DeviceMappingTable:
    """
    Hash table for device-to-accounts mappings
    
    Tracks which devices are associated with which accounts
    Useful for detecting shared devices (fraud indicator)
    """
    
    def __init__(self):
        """Initialize device mapping hash table"""
        self.devices: Dict[str, DeviceInfo] = {}
    
    def add_or_update(self, device_id: str, user_id: str) -> None:
        """
        Add or update device mapping
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            user_id: User identifier
        """
        if device_id not in self.devices:
            self.devices[device_id] = DeviceInfo(
                device_id=device_id,
                associated_accounts=[user_id],
                first_seen=datetime.now(),
                last_seen=datetime.now(),
                transaction_count=1
            )
        else:
            # Update existing device
            device_info = self.devices[device_id]
            if user_id not in device_info.associated_accounts:
                device_info.associated_accounts.append(user_id)
            device_info.last_seen = datetime.now()
            device_info.transaction_count += 1
    
    def get(self, device_id: str) -> Optional[DeviceInfo]:
        """
        Get device information
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            
        Returns:
            DeviceInfo if exists, None otherwise
        """
        return self.devices.get(device_id)
    
    def get_associated_accounts(self, device_id: str) -> List[str]:
        """
        Get all accounts associated with a device
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            
        Returns:
            List of user IDs
        """
        device_info = self.get(device_id)
        return device_info.associated_accounts if device_info else []
    
    def is_shared_device(self, device_id: str, threshold: int = 2) -> bool:
        """
        Check if device is shared among multiple accounts
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            threshold: Number of accounts to consider "shared"
            
        Returns:
            True if device is shared
        """
        accounts = self.get_associated_accounts(device_id)
        return len(accounts) >= threshold
    
    def flag_device(self, device_id: str) -> bool:
        """
        Flag a device as suspicious
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            
        Returns:
            True if flagged, False if device not found
        """
        if device_id in self.devices:
            self.devices[device_id].flagged = True
            return True
        return False
    
    def is_flagged(self, device_id: str) -> bool:
        """
        Check if device is flagged
        Time Complexity: O(1) average
        
        Args:
            device_id: Device identifier
            
        Returns:
            True if flagged
        """
        device_info = self.get(device_id)
        return device_info.flagged if device_info else False
    
    def __len__(self) -> int:
        """Return number of devices"""
        return len(self.devices)


class RiskScoreCache:
    """
    Temporary hash table for transaction risk scores
    
    Stores risk assessments during processing
    Useful for debugging and analytics
    """
    
    def __init__(self, max_size: int = 10_000):
        """
        Initialize risk score cache
        
        Args:
            max_size: Maximum entries to keep (LRU eviction)
        """
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.max_size = max_size
    
    def add(self, txn_id: str, risk_data: Dict[str, Any]) -> None:
        """
        Add risk assessment to cache
        Time Complexity: O(1) average
        
        Args:
            txn_id: Transaction identifier
            risk_data: Risk assessment data
        """
        # Simple size limit (could use LRU for production)
        if len(self.cache) >= self.max_size:
            # Remove oldest entry
            oldest_key = next(iter(self.cache))
            del self.cache[oldest_key]
        
        self.cache[txn_id] = risk_data
    
    def get(self, txn_id: str) -> Optional[Dict[str, Any]]:
        """
        Get risk assessment
        Time Complexity: O(1) average
        
        Args:
            txn_id: Transaction identifier
            
        Returns:
            Risk data if exists, None otherwise
        """
        return self.cache.get(txn_id)
    
    def clear(self) -> None:
        """Clear all cached risk scores"""
        self.cache.clear()
    
    def __len__(self) -> int:
        """Return number of cached assessments"""
        return len(self.cache)


# Example usage and testing
if __name__ == "__main__":
    # Test AccountProfileTable
    print("Testing AccountProfileTable:")
    profile_table = AccountProfileTable()
    
    # Create and add profile
    profile = AccountProfile(
        user_id="237670123456",
        account_created=datetime(2024, 1, 15),
        risk_score=25,
        typical_locations=["Douala", "Bonaberi"],
        device_history=["device_abc"],
        average_daily_transactions=3.0,
        average_transaction_amount=5000.0
    )
    
    profile_table.add_or_update("237670123456", profile)
    
    # Retrieve profile
    retrieved = profile_table.get("237670123456")
    print(f"Retrieved profile: {retrieved.user_id}, Risk Score: {retrieved.risk_score}")
    print(f"Account age: {retrieved.account_age_days} days")
    print(f"Is new account? {retrieved.is_new_account()}")
    
    # Test DeviceMappingTable
    print("\nTesting DeviceMappingTable:")
    device_table = DeviceMappingTable()
    
    device_table.add_or_update("device_123", "237670111111")
    device_table.add_or_update("device_123", "237670222222")  # Shared device!
    
    print(f"Is device_123 shared? {device_table.is_shared_device('device_123')}")
    print(f"Associated accounts: {device_table.get_associated_accounts('device_123')}")
