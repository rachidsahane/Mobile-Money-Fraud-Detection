"""
Fraud Detection Pipeline
Orchestrates all data structures and rules to detect fraud in real-time
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from models import Transaction, RiskAssessment, AccountProfile, DeviceInfo, Decision, TransactionType
from data_structures.bloom_filter import BloomFilter
from data_structures.circular_buffer import CircularBuffer
from data_structures.hash_tables import AccountProfileTable, DeviceMappingTable, RiskScoreCache
from data_structures.fraud_graph import FraudGraph
from data_structures.trie import USSDCodeTrie, TransactionSequenceTrie, AgentCodeTrie
from data_structures.transaction_queue import TransactionQueue
from rules.velocity_rules import VelocityRules
from rules.mule_rules import MuleRules
from rules.takeover_rules import TakeoverRules
from risk_scorer import RiskScorer
from datetime import datetime
from typing import Dict, List, Optional
import time
import config
import queue
import threading


class FraudDetectionEngine:
    """
    Main fraud detection engine
    
    Orchestrates all data structures and rules to process transactions
    with <100ms latency and >1000 TPS throughput
    """
    
    def __init__(self, db_adapter=None):
        """Initialize all data structures and rule engines"""
        
        self.db_adapter = db_adapter
        
        # Blacklist checking (Step 1)
        self.blacklist = BloomFilter(
            size=config.BLOOM_FILTER_SIZE,
            hash_count=config.BLOOM_FILTER_HASH_COUNT
        )
        
        # Profile management (Step 2)
        self.account_profiles = AccountProfileTable(
            initial_capacity=config.HASH_TABLE_INITIAL_CAPACITY
        )
        self.device_mapping = DeviceMappingTable()
        self.risk_cache = RiskScoreCache()
        
        # Velocity tracking (Step 3)
        self.account_buffers: Dict[str, CircularBuffer] = {}
        
        # Pattern matching (Step 4)
        self.ussd_trie = USSDCodeTrie()
        self.sequence_trie = TransactionSequenceTrie()
        self.agent_trie = AgentCodeTrie()
        
        # Relationship analysis (Step 5)
        self.fraud_graph = FraudGraph()
        
        # Transaction queue for async processing
        self.transaction_queue = TransactionQueue(capacity=config.QUEUE_CAPACITY)
        
        # Rule engines
        self.velocity_rules = VelocityRules(self.account_buffers, self.account_profiles)
        self.mule_rules = MuleRules(self.account_buffers, self.account_profiles)
        self.takeover_rules = TakeoverRules(
            self.account_buffers,
            self.account_profiles,
            self.device_mapping,
            self.fraud_graph
        )
        
        # Risk scorer
        self.risk_scorer = RiskScorer()
        
        # Performance metrics
        self.total_transactions_processed = 0
        self.total_blocked = 0
        self.total_flagged = 0
        self.total_allowed = 0
        self.total_processing_time_ms = 0.0
        
        # Database background worker
        self.db_queue = queue.Queue()
        self.stop_event = threading.Event()
        if self.db_adapter:
            self._start_db_worker()

        # Initialize suspicious patterns
        self._initialize_patterns()
    
    def _start_db_worker(self):
        """Start the background database worker thread"""
        self.worker_thread = threading.Thread(target=self._db_worker, daemon=True)
        self.worker_thread.start()

    def _db_worker(self):
        """Background worker to handle database persistence"""
        while not self.stop_event.is_set():
            try:
                # Get task with timeout to check stop_event occasionally
                task = self.db_queue.get(timeout=1.0)
                
                task_type, data = task
                
                try:
                    if task_type == "transaction":
                        self.db_adapter.add_transaction(data)
                    elif task_type == "profile":
                        self.db_adapter.update_profile(data)
                except Exception as e:
                    print(f"DB Worker Error: {e}")
                finally:
                    self.db_queue.task_done()
                    
            except queue.Empty:
                continue
            except Exception as e:
                print(f"DB Worker Critical Error: {e}")

    def _initialize_patterns(self):
        """Initialize known fraud patterns in Tries"""
        
        # Add fraudulent USSD codes
        self.ussd_trie.add_fraudulent_code("*170*1*3*9#", "Fake MTN transfer", 80)
        self.ussd_trie.add_fraudulent_code("*133*5*2*7#", "Fake Orange code", 80)
        self.ussd_trie.add_fraudulent_code("*888#", "Known scam", 90)
        
        # Add suspicious transaction sequences
        self.sequence_trie.add_suspicious_sequence("SSSSS", "Rapid sends (velocity attack)", 40)
        self.sequence_trie.add_suspicious_sequence("SSSSSS", "Extreme velocity attack", 50)
        self.sequence_trie.add_suspicious_sequence("RSRS", "Receive-Send mule pattern", 50)
        self.sequence_trie.add_suspicious_sequence("RSRSRS", "Repeated mule pattern", 60)
        
        # Add fake agent patterns
        self.agent_trie.add_fake_agent_pattern("AGENT_99999", "Sequential test code")
        self.agent_trie.add_fake_agent_pattern("AGENT_00000", "Placeholder code")
        self.agent_trie.add_fake_agent_pattern("AGENT_TEST", "Testing prefix")
    
    def _ensure_account_buffer(self, user_id: str) -> CircularBuffer:
        """
        Ensure circular buffer exists for account
        
        Args:
            user_id: User identifier
            
        Returns:
            CircularBuffer for the account
        """
        if user_id not in self.account_buffers:
            self.account_buffers[user_id] = CircularBuffer(
                capacity=config.CIRCULAR_BUFFER_SIZE
            )
        return self.account_buffers[user_id]
    
    def _ensure_account_profile(self, user_id: str, transaction: Transaction) -> AccountProfile:
        """
        Ensure account profile exists
        
        Args:
            user_id: User identifier
            transaction: Current transaction (for creating new profile)
            
        Returns:
            AccountProfile
        """
        profile = self.account_profiles.get(user_id)
        if profile is None:
            # Create new profile
            profile = AccountProfile(
                user_id=user_id,
                account_created=transaction.timestamp,  # Approximate
                risk_score=0
            )
            self.account_profiles.add_or_update(user_id, profile)
        
        return profile
    
    def _hydrate_from_db(self, user_id: str):
        """
        Hydrate in-memory state from database for a specific user.
        This ensures we are using the latest data from the 'System of Record'.
        """
        if not self.db_adapter:
            return

        # 1. Hydrate Profile
        # Only verify against DB if not in memory or to refresh (caching strategy could vary)
        # For this prototype, we check if we have it, if not fetch.
        if user_id not in self.account_profiles: # Accessing via __contains__
            db_profile = self.db_adapter.get_profile(user_id)
            if db_profile:
                # Convert DB profile to Domain Profile
                profile = AccountProfile(
                    user_id=db_profile.user_id,
                    account_created=db_profile.account_created,
                    risk_score=db_profile.risk_score,
                    typical_locations=db_profile.typical_locations.split(',') if db_profile.typical_locations else [],
                    device_history=db_profile.device_history.split(',') if db_profile.device_history else [],
                    average_daily_transactions=db_profile.average_daily_transactions,
                    is_blacklisted=db_profile.is_blacklisted
                )
                self.account_profiles.add_or_update(user_id, profile)

        # 2. Hydrate Transaction History (Circular Buffer)
        if user_id not in self.account_buffers:
            # Create buffer
            self._ensure_account_buffer(user_id)
            buffer = self.account_buffers[user_id]
            
            # Fetch recent transactions from DB
            recent_db_txns = self.db_adapter.get_recent_transactions(user_id, limit=config.CIRCULAR_BUFFER_SIZE)
            
            # Convert and load into buffer (DB returns newest first, we need oldest first for buffer usually, but circular buffer handles it)
            # Actually, CircularBuffer.add appends. So we should add oldest -> newest.
            for db_txn in reversed(recent_db_txns):
                 # Map DBTransaction to Transaction model
                 # Note: This is an approximation as DB might not store all fields or exact types
                 from models import Platform, Location
                 
                 # Basic mapping
                 try:
                     txn_type_enum = TransactionType(db_txn.txn_type)
                 except:
                     txn_type_enum = TransactionType.SEND

                 loc = None
                 if db_txn.location_city:
                     loc = Location(0, 0, db_txn.location_city) # Lat/Long might be lost if not stored
                 
                 restored_txn = Transaction(
                     txn_id=db_txn.txn_id,
                     user_id=db_txn.user_id,
                     amount=db_txn.amount,
                     txn_type=txn_type_enum,
                     timestamp=db_txn.timestamp,
                     recipient_id=db_txn.recipient_id,
                     device_id=db_txn.device_id,
                     location=loc,
                     platform=Platform(db_txn.platform) if db_txn.platform else Platform.MTN
                 )
                 buffer.add(restored_txn)

    def process_transaction(self, transaction: Transaction) -> RiskAssessment:
        """
        Process a single transaction through the detection pipeline
        
        Args:
            transaction: Transaction to process
            
        Returns:
            RiskAssessment with decision
        """
        start_time = time.time()
        
        # HYDRATION STEP: Retrieve historical data from Database
        self._hydrate_from_db(transaction.user_id)
        
        # Create risk assessment
        assessment = RiskAssessment(
            txn_id=transaction.txn_id,
            total_risk_score=0
        )
        
        # Step 1: Blacklist Check (O(k) ~ 7 hash operations)
        blacklist_check_start = time.time()
        
        if self.blacklist.contains(transaction.user_id):
            assessment.checks_performed["blacklist"] = "FAIL_USER_BLACKLISTED"
            assessment.total_risk_score += 100  # Auto-block
            assessment.finalize_decision()
            return assessment
        
        if transaction.recipient_id and self.blacklist.contains(transaction.recipient_id):
            assessment.checks_performed["blacklist"] = "FAIL_RECIPIENT_BLACKLISTED"
            assessment.total_risk_score += 80
        else:
            assessment.checks_performed["blacklist"] = "PASS"
        
        # Step 2: Profile Lookup and Update (O(1))
        self._ensure_account_buffer(transaction.user_id)
        profile = self._ensure_account_profile(transaction.user_id, transaction)
        
        # Update device mapping
        if transaction.device_id:
            self.device_mapping.add_or_update(transaction.device_id, transaction.user_id)
            self.account_profiles.add_device_to_history(transaction.user_id, transaction.device_id)
        
        # Update location
        if transaction.location and transaction.location.city not in profile.typical_locations:
            profile.typical_locations.append(transaction.location.city)
        
        assessment.checks_performed["profile"] = "LOADED"
        
        # Step 3: Velocity Analysis (O(n) where n=buffer size=20)
        velocity_results = self.velocity_rules.check_all(transaction)
        for result in velocity_results:
            assessment.add_rule_result(result)
        
        assessment.checks_performed["velocity"] = f"{len(velocity_results)} rules triggered" if velocity_results else "PASS"
        
        # Step 4: Pattern Matching (O(L) where L=pattern length)
        # Check USSD code
        if transaction.ussd_code:
            ussd_check = self.ussd_trie.check_ussd_code(transaction.ussd_code)
            if ussd_check["is_fraudulent"]:
                from models import RuleResult
                assessment.add_rule_result(
                    RuleResult(
                        "USSD_FRAUD",
                        ussd_check["risk_score"],
                        f"Fraudulent USSD: {transaction.ussd_code} - {ussd_check['description']}"
                    )
                )
        
        # Check transaction sequence
        buffer = self.account_buffers.get(transaction.user_id)
        if buffer:
            recent_txns = buffer.get_all()
            txn_types = [str(t.txn_type.value) if hasattr(t, 'txn_type') else "X" for t in recent_txns[-5:]]
            seq_check = self.sequence_trie.check_sequence(txn_types)
            if seq_check["pattern_detected"]:
                from models import RuleResult
                assessment.add_rule_result(
                    RuleResult(
                        "SEQ_PATTERN",
                        seq_check["risk_score"],
                        f"Suspicious sequence: {seq_check['sequence']} - {seq_check['description']}"
                    )
                )
        
        assessment.checks_performed["pattern"] = "CHECKED"
        
        # Step 5: Mule Account Detection
        mule_results = self.mule_rules.check_all(transaction)
        for result in mule_results:
            assessment.add_rule_result(result)
        
        assessment.checks_performed["mule"] = f"{len(mule_results)} rules triggered" if mule_results else "PASS"
        
        # Step 6: Account Takeover Detection
        takeover_results = self.takeover_rules.check_all(transaction)
        for result in takeover_results:
            assessment.add_rule_result(result)
        
        assessment.checks_performed["takeover"] = f"{len(takeover_results)} rules triggered" if takeover_results else "PASS"
        
        # Step 7: Graph Analysis (Optional, depth-limited)
        # Update graph
        if transaction.device_id:
            self.fraud_graph.add_device_usage_edge(transaction.user_id, transaction.device_id)
        
        if transaction.recipient_id and transaction.is_outgoing():
            self.fraud_graph.add_transaction_edge(
                transaction.user_id,
                transaction.recipient_id,
                transaction.amount,
                transaction.timestamp
            )
        
        assessment.checks_performed["graph"] = "UPDATED"
        
        # Step 8: Apply Rule Combinations
        all_rules = list(assessment.rules_triggered)
        combined_rules = self.risk_scorer.apply_rule_combinations(all_rules)
        assessment.rules_triggered = combined_rules
        assessment.total_risk_score = sum(r.score for r in combined_rules if r.triggered)
        
        # Step 9: Finalize Decision
        assessment.finalize_decision()
        
        # Update buffer AFTER processing
        self.account_buffers[transaction.user_id].add(transaction)
        
        # --- DATABASE PERSISTENCE (ASYNC) ---
        if self.db_adapter:
            # Enqueue Transaction
            txn_data = {
                "txn_id": transaction.txn_id,
                "user_id": transaction.user_id,
                "amount": transaction.amount,
                "txn_type": transaction.txn_type.value,
                "timestamp": transaction.timestamp,
                "recipient_id": transaction.recipient_id,
                "device_id": transaction.device_id,
                "platform": transaction.platform.value if hasattr(transaction, 'platform') else "MTN",
                "risk_score": assessment.total_risk_score,
                "decision": assessment.decision.value
            }
            self.db_queue.put(("transaction", txn_data))
            
            # Enqueue Profile
            profile_data = {
                "user_id": profile.user_id,
                "account_created": profile.account_created,
                "risk_score": profile.risk_score,
                "typical_locations": ",".join(profile.typical_locations),
                "device_history": ",".join(profile.device_history),
                "is_blacklisted": profile.is_blacklisted
            }
            self.db_queue.put(("profile", profile_data))
        # ----------------------------

        # Calculate processing time
        end_time = time.time()
        processing_time_ms = (end_time - start_time) * 1000
        assessment.processing_time_ms = processing_time_ms
        
        # Update metrics
        self.total_transactions_processed += 1
        self.total_processing_time_ms += processing_time_ms
        
        if assessment.decision == Decision.BLOCK:
            self.total_blocked += 1
        elif assessment.decision == Decision.FLAG:
            self.total_flagged += 1
        else:
            self.total_allowed += 1
        
        # Cache assessment
        self.risk_cache.add(transaction.txn_id, assessment.__dict__)
        
        return assessment
    
    def add_to_blacklist(self, entity: str):
        """Add entity (account, device, phone number) to blacklist"""
        self.blacklist.add(entity)
    
    def get_statistics(self) -> Dict[str, any]:
        """Get engine statistics"""
        avg_latency = (
            self.total_processing_time_ms / self.total_transactions_processed 
            if self.total_transactions_processed > 0 else 0
        )
        
        return {
            "transactions_processed": self.total_transactions_processed,
            "blocked": self.total_blocked,
            "flagged": self.total_flagged,
            "allowed": self.total_allowed,
            "avg_latency_ms": round(avg_latency, 2),
            "total_processing_time_ms": round(self.total_processing_time_ms, 2),
            "blacklist_entries": len(self.blacklist),
            "account_profiles": len(self.account_profiles),
            "active_buffers": len(self.account_buffers),
            "graph_stats": self.fraud_graph.stats(),
            "db_queue_size": self.db_queue.qsize() if hasattr(self, 'db_queue') else 0
        }


# Example usage and testing
if __name__ == "__main__":
    from models import TransactionType, Platform, Location
    from datetime import datetime, timedelta
    
    print("Initializing Fraud Detection Engine...")
    engine = FraudDetectionEngine()
    
    # Add some blacklisted accounts
    engine.add_to_blacklist("237670FRAUD1")
    engine.add_to_blacklist("237670FRAUD2")
    
    print("Processing test transactions...\n")
    
    # Test Case 1: Normal transaction
    print("=" * 70)
    print("Test Case 1: Normal Transaction")
    print("=" * 70)
    normal_txn = Transaction(
        txn_id="TXN_NORMAL_001",
        user_id="237670123456",
        amount=5000,
        txn_type=TransactionType.SEND,
        timestamp=datetime.now(),
        recipient_id="237670654321",
        device_id="DEVICE_NORMAL_123",
        location=Location(4.0511, 9.7679, "Douala")
    )
    
    assessment = engine.process_transaction(normal_txn)
    print(f"Decision: {assessment.decision.value}")
    print(f"Risk Score: {assessment.total_risk_score}")
    print(f"Processing Time: {assessment.processing_time_ms:.2f}ms")
    print(f"Rules Triggered: {len(assessment.rules_triggered)}")
    
    # Test Case 2: Velocity Attack
    print("\n" + "=" * 70)
    print("Test Case 2: Velocity Attack (6 rapid sends)")
    print("=" * 70)
    
    attacker = "237670ATTACKER"
    base_time = datetime.now()
    
    for i in range(6):
        txn = Transaction(
            txn_id=f"TXN_VELOCITY_{i:03d}",
            user_id=attacker,
            amount=15000,
            txn_type=TransactionType.SEND,
            timestamp=base_time + timedelta(minutes=i),
            recipient_id=f"237670VICTIM{i}",
            device_id="DEVICE_ATTACKER_456"
        )
        
        assessment = engine.process_transaction(txn)
        
        if i == 5:  # Last transaction
            print(f"Decision: {assessment.decision.value}")
            print(f"Risk Score: {assessment.total_risk_score}")
            print(f"Processing Time: {assessment.processing_time_ms:.2f}ms")
            print(f"Rules Triggered:")
            for rule in assessment.rules_triggered:
                print(f"  [{rule.rule_id}] +{rule.score} - {rule.reason}")
    
    # Print final statistics
    print("\n" + "=" * 70)
    print("Engine Statistics")
    print("=" * 70)
    stats = engine.get_statistics()
    for key, value in stats.items():
        if key != "graph_stats":
            print(f"{key}: {value}")
