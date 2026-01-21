"""
Velocity Attack Detection Rules (V1-V5)
Detects rapid transaction patterns indicative of account draining
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from models import Transaction, RuleResult, AccountProfile
from data_structures.circular_buffer import CircularBuffer
from data_structures.hash_tables import AccountProfileTable
from datetime import datetime, time
from typing import List
import config


class VelocityRules:
    """
    Velocity attack detection rules
    
    Detects:
    - Multiple rapid transactions
    - High amount velocity
    - Recipient diversity
    - Night-time activity
    - Agent hopping
    """
    
    def __init__(self, account_buffers: dict, profile_table: AccountProfileTable):
        """
        Initialize velocity rules
        
        Args:
            account_buffers: Dictionary mapping user_id to CircularBuffer
            profile_table: Account profile hash table
        """
        self.account_buffers = account_buffers
        self.profile_table = profile_table
    
    def check_v1_transaction_count_threshold(self, transaction: Transaction) -> RuleResult:
        """
        Rule V1: Transaction Count Threshold
        
        IF transaction_count > 5 in 5-minute window
           AND all transactions are outgoing (sends/withdrawals)
        THEN risk_score += 40
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        user_id = transaction.user_id
        buffer = self.account_buffers.get(user_id)
        
        if buffer is None:
            return RuleResult("V1", 0, "No transaction history", triggered=False)
        
        # Get transactions in last 5 minutes
        recent_txns = buffer.get_within_window(
            config.VELOCITY_TIME_WINDOW_MINUTES,
            transaction.timestamp
        )
        
        # Count outgoing transactions
        outgoing_count = sum(
            1 for txn in recent_txns 
            if hasattr(txn, 'is_outgoing') and txn.is_outgoing()
        )
        
        if outgoing_count >= config.VELOCITY_TRANSACTION_COUNT:
            return RuleResult(
                "V1",
                40,
                f"{outgoing_count} outgoing transactions in {config.VELOCITY_TIME_WINDOW_MINUTES} minutes"
            )
        
        return RuleResult("V1", 0, "Within normal velocity", triggered=False)
    
    def check_v2_amount_velocity(self, transaction: Transaction) -> RuleResult:
        """
        Rule V2: Amount Velocity
        
        IF total_amount > 50,000 XAF in 10-minute window
           AND transaction_count > 3
        THEN risk_score += 35
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        user_id = transaction.user_id
        buffer = self.account_buffers.get(user_id)
        
        if buffer is None:
            return RuleResult("V2", 0, "No transaction history", triggered=False)
        
        # Get transactions in last 10 minutes
        recent_txns = buffer.get_within_window(10, transaction.timestamp)
        
        if len(recent_txns) <= 3:
            return RuleResult("V2", 0, "Insufficient transaction count", triggered=False)
        
        # Calculate total amount
        total_amount = sum(
            txn.amount for txn in recent_txns 
            if hasattr(txn, 'amount')
        )
        
        if total_amount > config.VELOCITY_AMOUNT_THRESHOLD:
            return RuleResult(
                "V2",
                35,
                f"Total amount {total_amount:,.0f} XAF in 10 minutes ({len(recent_txns)} transactions)"
            )
        
        return RuleResult("V2", 0, "Amount velocity normal", triggered=False)
    
    def check_v3_recipient_diversity(self, transaction: Transaction) -> RuleResult:
        """
        Rule V3: Recipient Diversity
        
        IF unique_recipients > 4 in 5-minute window
           AND recipients are new (not in user's history)
        THEN risk_score += 30
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        user_id = transaction.user_id
        buffer = self.account_buffers.get(user_id)
        profile = self.profile_table.get(user_id)
        
        if buffer is None:
            return RuleResult("V3", 0, "No transaction history", triggered=False)
        
        # Get unique recipients in last 5 minutes
        unique_recipients = buffer.count_unique_recipients_in_window(
            config.VELOCITY_TIME_WINDOW_MINUTES,
            transaction.timestamp
        )
        
        if unique_recipients > 4:
            # Check if recipients are new (simplified - in production, track recipient history)
            return RuleResult(
                "V3",
                30,
                f"{unique_recipients} unique recipients in {config.VELOCITY_TIME_WINDOW_MINUTES} minutes"
            )
        
        return RuleResult("V3", 0, "Recipient diversity normal", triggered=False)
    
    def check_v4_nighttime_activity(self, transaction: Transaction) -> RuleResult:
        """
        Rule V4: Night-time Activity
        
        IF transaction_time between 00:00 - 05:00
           AND transaction_count > 3 in 15 minutes
           AND user's typical activity is daytime
        THEN risk_score += 25
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        txn_time = transaction.timestamp.time()
        
        # Check if night-time (00:00 - 05:00)
        night_start = time(config.NIGHT_TIME_START, 0)
        night_end = time(config.NIGHT_TIME_END, 0)
        
        is_night = night_start <= txn_time or txn_time <= night_end
        
        if not is_night:
            return RuleResult("V4", 0, "Not night-time", triggered=False)
        
        # Check transaction count in last 15 minutes
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("V4", 0, "No transaction history", triggered=False)
        
        txn_count = buffer.count_within_window(15, transaction.timestamp)
        
        if txn_count > 3:
            return RuleResult(
                "V4",
                25,
                f"{txn_count} transactions during night-time ({txn_time.strftime('%H:%M')})"
            )
        
        return RuleResult("V4", 0, "Night-time activity normal", triggered=False)
    
    def check_v5_agent_hopping(self, transaction: Transaction) -> RuleResult:
        """
        Rule V5: Agent Hopping
        
        IF cash_withdrawals at > 3 different agents in 30 minutes
           AND agents are > 5km apart
        THEN risk_score += 45
        
        Args:
            transaction: Current transaction
            
        Returns:
            RuleResult with score and details
        """
        from models import TransactionType
        
        # Only check for cash-out transactions
        if transaction.txn_type != TransactionType.CASH_OUT:
            return RuleResult("V5", 0, "Not a cash-out transaction", triggered=False)
        
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer is None:
            return RuleResult("V5", 0, "No transaction history", triggered=False)
        
        # Get cash-out transactions in last 30 minutes
        recent_txns = buffer.filter_by_type(
            "CASH_OUT",
            window_minutes=config.AGENT_HOPPING_TIME_MINUTES,
            current_time=transaction.timestamp
        )
        
        # Count unique agents
        unique_agents = set()
        for txn in recent_txns:
            if hasattr(txn, 'agent_id') and txn.agent_id:
                unique_agents.add(txn.agent_id)
        
        if len(unique_agents) > config.AGENT_HOPPING_COUNT:
            # In production, would also check distance between agents
            return RuleResult(
                "V5",
                45,
                f"Cash withdrawals at {len(unique_agents)} different agents in 30 minutes"
            )
        
        return RuleResult("V5", 0, "Agent usage normal", triggered=False)
    
    def check_all(self, transaction: Transaction) -> List[RuleResult]:
        """
        Check all velocity rules
        
        Args:
            transaction: Current transaction
            
        Returns:
            List of triggered rules
        """
        results = [
            self.check_v1_transaction_count_threshold(transaction),
            self.check_v2_amount_velocity(transaction),
            self.check_v3_recipient_diversity(transaction),
            self.check_v4_nighttime_activity(transaction),
            self.check_v5_agent_hopping(transaction)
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
    
    test_user = "237670123456"
    account_buffers[test_user] = CircularBuffer(capacity=20)
    
    # Add profile
    profile = AccountProfile(
        user_id=test_user,
        account_created=datetime(2024, 1, 1)
    )
    profile_table.add_or_update(test_user, profile)
    
    velocity_rules = VelocityRules(account_buffers, profile_table)
    
    # Simulate velocity attack: 6 rapid sends
    print("Simulating Velocity Attack:")
    base_time = datetime.now().replace(hour=2, minute=30)  # Night-time
    
    for i in range(6):
        txn = Transaction(
            txn_id=f"TXN_{i:04d}",
            user_id=test_user,
            amount=15000,
            txn_ =TransactionType.SEND,
            timestamp=base_time + timedelta(minutes=i),
            recipient_id=f"23767{i:07d}"
        )
        
        # Add to buffer
        account_buffers[test_user].add(txn)
        
        # Check rules
        if i == 5:  # Check on 6th transaction
            triggered_rules = velocity_rules.check_all(txn)
            print(f"\nTriggered Rules for Transaction {i+1}:")
            for rule in triggered_rules:
                print(f"  {rule.rule_id}: +{rule.score} - {rule.reason}")
            
            total_score = sum(r.score for r in triggered_rules)
            print(f"\nTotal Velocity Risk Score: {total_score}")
