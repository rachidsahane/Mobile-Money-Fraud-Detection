"""
Mule Account Detection Rules (M1-M5)
Detects accounts used for money laundering and pass-through behavior
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from models import Transaction, RuleResult, AccountProfile
from data_structures.circular_buffer import CircularBuffer
from data_structures.hash_tables import AccountProfileTable
from datetime import datetime, timedelta
from typing import List
import config


class MuleRules:
    """
    Mule account detection rules
    
    Detects:
    - Pass-through velocity (rapid in/out)
    - New account large transactions
    - Funnel patterns (multiple inflows, single outflow)
    - Zero balance maintenance
    - Minimal transaction history with sudden spikes
    """
    
    def __init__(self, account_buffers: dict, profile_table: AccountProfileTable):
        """
        Initialize mule rules
        
        Args:
            account_buffers: Dictionary mapping user_id to CircularBuffer
            profile_table: Account profile hash table
        """
        self.account_buffers = account_buffers
        self.profile_table = profile_table
    
    def check_m1_passthrough_velocity(self, transaction: Transaction) -> RuleResult:
        """
        Rule M1: Pass-Through Velocity
        
        IF incoming_transaction
           AND outgoing_transaction within 5 minutes
           AND outgoing_amount ≥ 85% of incoming_amount
        THEN risk_score += 50
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        from models import TransactionType
        
        # Only check for outgoing transactions
        if not transaction.is_outgoing():
            return RuleResult("M1", 0, "Not an outgoing transaction", triggered=False)
        
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("M1", 0, "No transaction history", triggered=False)
        
        # Get recent incoming transactions (last 5 minutes)
        recent_txns = buffer.get_within_window(
            config.MULE_PASSTHROUGH_TIME_MINUTES,
            transaction.timestamp
        )
        
        # Find incoming transactions
        for txn in recent_txns:
            if hasattr(txn, 'is_incoming') and txn.is_incoming():
                # Check if current outgoing amount is >= 85% of incoming
                percentage = (transaction.amount / txn.amount * 100) if txn.amount > 0 else 0
                
                if percentage >= config.MULE_PASSTHROUGH_PERCENTAGE:
                    time_diff = (transaction.timestamp - txn.timestamp).total_seconds() / 60
                    return RuleResult(
                        "M1",
                        50,
                        f"Pass-through: {percentage:.0f}% of incoming {txn.amount:,.0f} XAF within {time_diff:.1f} minutes"
                    )
        
        return RuleResult("M1", 0, "No pass-through pattern", triggered=False)
    
    def check_m2_new_account_large_transaction(self, transaction: Transaction) -> RuleResult:
        """
        Rule M2: New Account Large Transaction
        
        IF account_age < 7 days
           AND single_transaction_amount > 30,000 XAF
           AND transaction_type = "withdrawal" or "send"
        THEN risk_score += 55
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        profile = self.profile_table.get(transaction.user_id)
        
        if profile is None:
            # New account with no profile - high risk
            if transaction.is_outgoing() and transaction.amount > config.MULE_LARGE_TRANSACTION:
                return RuleResult(
                    "M2",
                    55,
                    f"Brand new account with large outgoing {transaction.amount:,.0f} XAF"
                )
            return RuleResult("M2", 0, "New account, amount within limits", triggered=False)
        
        # Check account age
        is_new = profile.is_new_account(threshold_days=config.MULE_NEW_ACCOUNT_DAYS)
        
        if is_new and transaction.is_outgoing() and transaction.amount > config.MULE_LARGE_TRANSACTION:
            return RuleResult(
                "M2",
                55,
                f"Account age {profile.account_age_days} days with large {transaction.amount:,.0f} XAF transaction"
            )
        
        return RuleResult("M2", 0, "Account age or amount acceptable", triggered=False)
    
    def check_m3_funnel_pattern(self, transaction: Transaction) -> RuleResult:
        """
        Rule M3: Funnel Pattern
        
        IF incoming_transactions from > 3 different sources in 1 hour
           AND total_incoming_amount > 50,000 XAF
           AND single_outgoing_transaction = 85-95% of total incoming
        THEN risk_score += 60
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        # Only check for outgoing transactions
        if not transaction.is_outgoing():
            return RuleResult("M3", 0, "Not an outgoing transaction", triggered=False)
        
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("M3", 0, "No transaction history", triggered=False)
        
        # Get transactions in last 60 minutes
        recent_txns = buffer.get_within_window(60, transaction.timestamp)
        
        # Find incoming transactions and unique sources
        incoming_sources = set()
        total_incoming = 0.0
        
        for txn in recent_txns:
            if hasattr(txn, 'is_incoming') and txn.is_incoming():
                # Use sender as source (for RECEIVE txn, would be in metadata)
                if hasattr(txn, 'recipient_id') and txn.recipient_id:
                    incoming_sources.add(txn.recipient_id)
                total_incoming += txn.amount
        
        # Check funnel criteria
        if len(incoming_sources) > 3 and total_incoming > 50000:
            consolidation_percentage = (transaction.amount / total_incoming * 100) if total_incoming > 0 else 0
            
            if 85 <= consolidation_percentage <= 95:
                return RuleResult(
                    "M3",
                    60,
                    f"Funnel: {len(incoming_sources)} sources, {total_incoming:,.0f} XAF → {consolidation_percentage:.0f}% out"
                )
        
        return RuleResult("M3", 0, "No funnel pattern detected", triggered=False)
    
    def check_m4_zero_balance_maintenance(self, transaction: Transaction) -> RuleResult:
        """
        Rule M4: Zero Balance Maintenance
        
        IF account_balance consistently < 1,000 XAF
           AND transaction_volume > 100,000 XAF in 24 hours
           AND pass-through_count > 5 in 24 hours
        THEN risk_score += 45
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        profile = self.profile_table.get(transaction.user_id)
        buffer = self.account_buffers.get(transaction.user_id)
        
        if buffer is None:
            return RuleResult("M4", 0, "No transaction history", triggered=False)
        
        # Get transactions in last 24 hours
        recent_txns = buffer.get_within_window(24 * 60, transaction.timestamp)
        
        # Calculate total volume
        total_volume = sum(txn.amount for txn in recent_txns if hasattr(txn, 'amount'))
        
        # Count pass-through occurrences (simplified)
        passthrough_count = 0
        for i, txn in enumerate(recent_txns):
            if hasattr(txn, 'is_incoming') and txn.is_incoming():
                # Look for outgoing within 5 minutes
                for j in range(i+1, len(recent_txns)):
                    next_txn = recent_txns[j]
                    if hasattr(next_txn, 'is_outgoing') and next_txn.is_outgoing():
                        time_diff = (next_txn.timestamp - txn.timestamp).total_seconds() / 60
                        if time_diff <= 5:
                            passthrough_count += 1
                            break
        
        # Check criteria (balance check would require actual balance data)
        if total_volume > 100000 and passthrough_count > 5:
            return RuleResult(
                "M4",
                45,
                f"High volume {total_volume:,.0f} XAF with {passthrough_count} pass-throughs in 24h"
            )
        
        return RuleResult("M4", 0, "Balance maintenance normal", triggered=False)
    
    def check_m5_minimal_transaction_history(self, transaction: Transaction) -> RuleResult:
        """
        Rule M5: Minimal Transaction History
        
        IF account_age > 30 days
           AND total_unique_transaction_partners < 3
           AND sudden_spike_in_activity (>10x normal)
        THEN risk_score += 40
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        profile = self.profile_table.get(transaction.user_id)
        
        if profile is None:
            return RuleResult("M5", 0, "No profile data", triggered=False)
        
        # Check account age
        if profile.account_age_days <= 30:
            return RuleResult("M5", 0, "Account too young for this rule", triggered=False)
        
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("M5", 0, "No transaction history", triggered=False)
        
        # Get recent transaction count (last hour)
        recent_count = buffer.count_within_window(60, transaction.timestamp)
        
        # Check for spike (>10x normal)
        if profile.average_daily_transactions > 0:
            hourly_normal = profile.average_daily_transactions / 24
            spike_factor = recent_count / hourly_normal if hourly_normal > 0 else 0
            
            if spike_factor > 10:
                return RuleResult(
                    "M5",
                    40,
                    f"Dormant account spike: {recent_count} txns in 1h (normal: {hourly_normal:.1f}/h, {spike_factor:.1f}x spike)"
                )
        
        return RuleResult("M5", 0, "Activity pattern normal", triggered=False)
    
    def check_all(self, transaction: Transaction) -> List[RuleResult]:
        """
        Check all mule account rules
        
        Args:
            transaction: Current transaction
            
        Returns:
            List of triggered rules
        """
        results = [
            self.check_m1_passthrough_velocity(transaction),
            self.check_m2_new_account_large_transaction(transaction),
            self.check_m3_funnel_pattern(transaction),
            self.check_m4_zero_balance_maintenance(transaction),
            self.check_m5_minimal_transaction_history(transaction)
        ]
        
        # Return only triggered rules
        return [r for r in results if r.triggered]


# Example usage and testing
if __name__ == "__main__":
    from datetime import datetime, timedelta
    from models import TransactionType, Platform, Location
    
    # Setup
    account_buffers = {}
    profile_table = AccountProfileTable()
    
    test_user = "237670888888"
    account_buffers[test_user] = CircularBuffer(capacity=20)
    
    # Add NEW account profile (< 7 days)
    profile = AccountProfile(
        user_id=test_user,
        account_created=datetime.now() - timedelta(days=3),  # 3 days old
        average_daily_transactions=0.5
    )
    profile_table.add_or_update(test_user, profile)
    
    mule_rules = MuleRules(account_buffers, profile_table)
    
    # Simulate mule behavior: Receive 40,000 XAF, send out 35,000 XAF immediately
    print("Simulating Mule Account Behavior:")
    base_time = datetime.now()
    
    # Incoming transaction
    incoming_txn = Transaction(
        txn_id="TXN_IN_001",
        user_id=test_user,
        amount=40000,
        txn_type=TransactionType.RECEIVE,
        timestamp=base_time
    )
    account_buffers[test_user].add(incoming_txn)
    
    # Outgoing transaction 2 minutes later (87.5% of incoming)
    outgoing_txn = Transaction(
        txn_id="TXN_OUT_001",
        user_id=test_user,
        amount=35000,
        txn_type=TransactionType.SEND,
        timestamp=base_time + timedelta(minutes=2),
        recipient_id="237670999999"
    )
    account_buffers[test_user].add(outgoing_txn)
    
    # Check rules
    triggered_rules = mule_rules.check_all(outgoing_txn)
    print(f"\nTriggered Rules:")
    for rule in triggered_rules:
        print(f"  {rule.rule_id}: +{rule.score} - {rule.reason}")
    
    total_score = sum(r.score for r in triggered_rules)
    print(f"\nTotal Mule Account Risk Score: {total_score}")
