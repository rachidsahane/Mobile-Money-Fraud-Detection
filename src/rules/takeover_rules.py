"""
Account Takeover Detection Rules (T1-T6)
Detects unauthorized access via SIM swaps, stolen PINs, or device compromise
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from models import Transaction, RuleResult, AccountProfile, Location
from data_structures.circular_buffer import CircularBuffer
from data_structures.hash_tables import AccountProfileTable, DeviceMappingTable
from data_structures.fraud_graph import FraudGraph
from datetime import datetime, timedelta
from typing import List, Optional
import config


class TakeoverRules:
    """
    Account takeover detection rules
    
    Detects:
    - New device + high-value transaction
    - Geographic impossibility
    - Failed login attempts followed by success
    - Settings changes + transactions
    - Unusual locations
    - Device switching patterns
    """
    
    def __init__(
        self,
        account_buffers: dict,
        profile_table: AccountProfileTable,
        device_table: DeviceMappingTable,
        fraud_graph: Optional[FraudGraph] = None
    ):
        """
        Initialize takeover rules
        
        Args:
            account_buffers: Dictionary mapping user_id to CircularBuffer
            profile_table: Account profile hash table
            device_table: Device mapping hash table
            fraud_graph: Optional fraud graph for relationship analysis
        """
        self.account_buffers = account_buffers
        self.profile_table = profile_table
        self.device_table = device_table
        self.fraud_graph = fraud_graph
    
    def check_t1_new_device_high_value(self, transaction: Transaction) -> RuleResult:
        """
        Rule T1: New Device + High-Value Transaction
        
        IF device_id not in user's device_history
           AND transaction_amount > 25,000 XAF
           AND time_since_device_first_seen < 10 minutes
        THEN risk_score += 65
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        if transaction.device_id is None:
            return RuleResult("T1", 0, "No device ID available", triggered=False)
        
        # Check if device is new for this user
        is_new = self.profile_table.is_new_device(transaction.user_id, transaction.device_id)
        
        if is_new and transaction.amount > config.TAKEOVER_HIGH_VALUE_AMOUNT:
            return RuleResult(
                "T1",
                65,
                f"New device {transaction.device_id[:15]}... with transaction of {transaction.amount:,.0f} XAF"
            )
        
        return RuleResult("T1", 0, "Device is recognized or amount acceptable", triggered=False)
    
    def check_t2_geographic_impossibility(self, transaction: Transaction) -> RuleResult:
        """
        Rule T2: Geographic Impossibility
        
        IF previous_location = Location_A at Time_T
           AND current_location = Location_B at Time_T+15min
           AND distance(Location_A, Location_B) > 50km
        THEN risk_score += 70 (impossible to travel that fast)
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        if transaction.location is None:
            return RuleResult("T2", 0, "No location data", triggered=False)
        
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("T2", 0, "No transaction history", triggered=False)
        
        # Get recent transactions with location data
        recent_txns = buffer.get_within_window(
            config.TAKEOVER_IMPOSSIBLE_TIME_MINUTES,
            transaction.timestamp
        )
        
        for prev_txn in reversed(recent_txns):  # Most recent first
            if hasattr(prev_txn, 'location') and prev_txn.location is not None:
                # Calculate distance
                distance = transaction.location.distance_to(prev_txn.location)
                time_diff_minutes = (transaction.timestamp - prev_txn.timestamp).total_seconds() / 60
                
                if distance > config.TAKEOVER_IMPOSSIBLE_DISTANCE_KM and time_diff_minutes < config.TAKEOVER_IMPOSSIBLE_TIME_MINUTES:
                    return RuleResult(
                        "T2",
                        70,
                        f"Impossible travel: {distance:.1f}km in {time_diff_minutes:.1f} minutes ({prev_txn.location.city} → {transaction.location.city})"
                    )
                break  # Only check against most recent location
        
        return RuleResult("T2", 0, "Geographic movement normal", triggered=False)
    
    def check_t3_failed_login_success(self, transaction: Transaction) -> RuleResult:
        """
        Rule T3: Failed Login Followed by Success
        
        IF failed_login_attempts > 3 in 10 minutes
           AND successful_login from new_device
           AND transaction within 5 minutes of successful login
        THEN risk_score += 60
        
        Note: Simplified implementation - would need login event data in production
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        # This rule would require login attempt data
        # Simplified: check if new device + recent transaction
        if transaction.device_id is None:
            return RuleResult("T3", 0, "No device ID available", triggered=False)
        
        is_new_device = self.profile_table.is_new_device(transaction.user_id, transaction.device_id)
        
        # In production, would check login attempts database
        # For now, flag new device transactions as potential
        if is_new_device:
            # Additional risk if combined with other factors
            buffer = self.account_buffers.get(transaction.user_id)
            if buffer and buffer.count_within_window(5, transaction.timestamp) == 1:
                # First transaction from new device within 5 minutes
                return RuleResult(
                    "T3",
                    60,
                    f"First transaction from new device within 5 minutes"
                )
        
        return RuleResult("T3", 0, "No suspicious login pattern", triggered=False)
    
    def check_t4_settings_change_transaction(self, transaction: Transaction) -> RuleResult:
        """
        Rule T4: Settings Change + Transaction
        
        IF PIN_changed or security_question_changed
           AND transaction within 15 minutes
           AND device_id is new
        THEN risk_score += 75
        
        Note: Simplified - would need settings change event data
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        # This would require settings change event tracking
        # Simplified implementation
        if transaction.device_id is None:
            return RuleResult("T4", 0, "No device ID available", triggered=False)
        
        is_new_device = self.profile_table.is_new_device(transaction.user_id, transaction.device_id)
        
        # In production, check settings_changes table
        # For now, high-value transaction from new device within minutes of first use
        profile = self.profile_table.get(transaction.user_id)
        if is_new_device and transaction.amount > config.TAKEOVER_HIGH_VALUE_AMOUNT:
            return RuleResult(
                "T4",
                75,
                f"High-value transaction from new device (potential after settings change)"
            )
        
        return RuleResult("T4", 0, "No suspicious settings change pattern", triggered=False)
    
    def check_t5_unusual_location(self, transaction: Transaction) -> RuleResult:
        """
        Rule T5: Unusual Location
        
        IF transaction_location NOT IN user's_typical_locations
           AND distance from user's_typical_locations > 100km
           AND user has no travel history to this location
        THEN risk_score += 40
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        if transaction.location is None:
            return RuleResult("T5", 0, "No location data", triggered=False)
        
        profile = self.profile_table.get(transaction.user_id)
        if profile is None or not profile.typical_locations:
            return RuleResult("T5", 0, "No typical location data", triggered=False)
        
        # Check if current city is in typical locations
        if transaction.location.city in profile.typical_locations:
            return RuleResult("T5", 0, "Location is typical for user", triggered=False)
        
        # Check distance from typical locations
        # Simplified: flag if city is unknown
        return RuleResult(
            "T5",
            40,
            f"Transaction in unusual location: {transaction.location.city} (typical: {', '.join(profile.typical_locations)})"
        )
    
    def check_t6_device_switching_pattern(self, transaction: Transaction) -> RuleResult:
        """
        Rule T6: Device Switching Pattern
        
        IF device_A goes inactive
           AND device_B becomes active within 2 hours
           AND device_B has never been used before
           AND high_value_transaction on device_B
        THEN risk_score += 55
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        if transaction.device_id is None:
            return RuleResult("T6", 0, "No device ID available", triggered=False)
        
        profile = self.profile_table.get(transaction.user_id)
        if profile is None or not profile.device_history:
            # No previous devices, this is first device
            if transaction.amount > config.TAKEOVER_HIGH_VALUE_AMOUNT:
                return RuleResult(
                    "T6",
                    55,
                    f"First device with high-value transaction {transaction.amount:,.0f} XAF"
                )
            return RuleResult("T6", 0, "First device, amount acceptable", triggered=False)
        
        # Check if current device is new
        is_new = transaction.device_id not in profile.device_history
        
        if is_new and transaction.amount > config.TAKEOVER_HIGH_VALUE_AMOUNT:
            # Check if there was recent activity from old device (would need timestamp tracking)
            return RuleResult(
                "T6",
                55,
                f"Device switch with high-value {transaction.amount:,.0f} XAF (old devices: {len(profile.device_history)})"
            )
        
        return RuleResult("T6", 0, "Device usage pattern normal", triggered=False)
    
    def check_all(self, transaction: Transaction) -> List[RuleResult]:
        """
        Check all account takeover rules
        
        Args:
            transaction: Current transaction
            
        Returns:
            List of triggered rules
        """
        results = [
            self.check_t1_new_device_high_value(transaction),
            self.check_t2_geographic_impossibility(transaction),
            self.check_t3_failed_login_success(transaction),
            self.check_t4_settings_change_transaction(transaction),
            self.check_t5_unusual_location(transaction),
            self.check_t6_device_switching_pattern(transaction)
        ]
        
        # Return only triggered rules
        return [r for r in results if r.triggered]


# Example usage and testing
if __name__ == "__main__":
    from datetime import datetime, timedelta
    from models import TransactionType, Platform
    
    # Setup
    account_buffers = {}
    profile_table = AccountProfileTable()
    device_table = DeviceMappingTable()
    
    test_user = "237670777777"
    account_buffers[test_user] = CircularBuffer(capacity=20)
    
    # Add profile with typical locations and devices
    profile = AccountProfile(
        user_id=test_user,
        account_created=datetime(2024, 1, 1),
        typical_locations=["Douala", "Bonaberi"],
        device_history=["DEVICE_OLD_123"]
    )
    profile_table.add_or_update(test_user, profile)
    
    takeover_rules = TakeoverRules(account_buffers, profile_table, device_table)
    
    # Simulate account takeover: New device in different city with geographic jump
    print("Simulating Account Takeover:")
    base_time = datetime.now()
    
    # Previous transaction in Douala
    prev_txn = Transaction(
        txn_id="TXN_NORMAL_001",
        user_id=test_user,
        amount=5000,
        txn_type=TransactionType.SEND,
        timestamp=base_time - timedelta(minutes=10),
        device_id="DEVICE_OLD_123",
        location=Location(latitude=4.0511, longitude=9.7679, city="Douala")
    )
    account_buffers[test_user].add(prev_txn)
    
    # Suspicious transaction: New device in Yaoundé (250km away) 10 minutes later
    suspicious_txn = Transaction(
        txn_id="TXN_TAKEOVER_001",
        user_id=test_user,
        amount=50000,  # High value
        txn_type=TransactionType.CASH_OUT,
        timestamp=base_time,
        device_id="DEVICE_FRAUDSTER_999",  # New device!
        location=Location(latitude=3.8480, longitude=11.5021, city="Yaoundé"),
        recipient_id="237670999999"
    )
    
    # Check rules
    triggered_rules = takeover_rules.check_all(suspicious_txn)
    print(f"\nTriggered Rules:")
    for rule in triggered_rules:
        print(f"  {rule.rule_id}: +{rule.score} - {rule.reason}")
    
    total_score = sum(r.score for r in triggered_rules)
    print(f"\nTotal Takeover Risk Score: {total_score}")
