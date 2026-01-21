"""
Comprehensive Test Suite for Mobile Money Fraud Detection System
Covers: Data Structures, Rules, Integration, and Data Loading

Using verbose output to explain test goals and results.
"""
import unittest
import sys
import os
import json
from datetime import datetime, timedelta
from pathlib import Path

# Add src and root to path
root_path = Path(__file__).parent.parent
sys.path.append(str(root_path))
sys.path.append(str(root_path / "src"))

from models import Transaction, TransactionType, Platform, Decision
from data_structures.bloom_filter import BloomFilter
from data_structures.circular_buffer import CircularBuffer
from data_structures.hash_tables import AccountProfileTable
from rules.velocity_rules import VelocityRules
from rules.mule_rules import MuleRules
from json_loader import JsonDataLoader
from ingestion import TransactionIngestion
from detection_pipeline import FraudDetectionEngine
import config

class TestDataStructures(unittest.TestCase):
    def test_bloom_filter(self):
        """
        TEST: Bloom Filter Membership
        GOAL: Verify O(k) blacklist checking.
        """
        print("\n" + "="*80)
        print("[TEST] Bloom Filter Membership (Blacklist Check)")
        print("DESCRIPTION: Verifying that we can add an item to the Bloom Filter and check its existence.")
        print("EXPECTATION: 'bad_user' should return TRUE, 'good_user' should return FALSE.")
        
        bf = BloomFilter(size=1000, hash_count=3)
        print("  > Adding 'bad_user' to Bloom Filter...")
        bf.add("bad_user")
        
        is_bad_in = bf.contains("bad_user")
        print(f"  > Check 'bad_user': {is_bad_in} (Expected: True)")
        self.assertTrue(is_bad_in)
        
        is_good_in = bf.contains("good_user")
        print(f"  > Check 'good_user': {is_good_in} (Expected: False)")
        self.assertFalse(is_good_in)
        print("[RESULT] PASS")

    def test_circular_buffer(self):
        """
        TEST: Circular Buffer Capacity & Overwrite
        GOAL: Verify O(1) sliding window storage.
        """
        print("\n" + "="*80)
        print("[TEST] Circular Buffer Storage")
        print("DESCRIPTION: Verifying that the buffer respects its capacity and overwrites old data.")
        print("EXPECTATION: Buffer size should not exceed 3. Oldest item '1' should be removed when '4' is added.")
        
        cb = CircularBuffer(capacity=3)
        print("  > Adding items 1, 2, 3...")
        cb.add(1)
        cb.add(2)
        cb.add(3)
        
        print(f"  > Current Buffer: {list(cb.buffer)}")
        self.assertEqual(len(cb), 3)
        
        print("  > Adding item 4 (Should overflow)...")
        cb.add(4)
        print(f"  > Current Buffer: {list(cb.buffer)}")
        
        self.assertEqual(len(cb), 3)
        self.assertNotIn(1, cb.buffer)
        self.assertIn(4, cb.buffer)
        print("[RESULT] PASS")

class TestFraudRules(unittest.TestCase):
    def setUp(self):
        self.buffers = {}
        self.profiles = AccountProfileTable()
        self.velocity_rules = VelocityRules(self.buffers, self.profiles)
        
    def test_velocity_rule_v1(self):
        """
        TEST: Velocity Rule V1 (High Transaction Count)
        GOAL: Verify that the system flags rapid consecutive transactions.
        """
        print("\n" + "="*80)
        print("[TEST] Velocity Rule V1: High Transaction Count")
        print("DESCRIPTION: Simulating a burst of 7 transactions in 1 minute.")
        print(f"EXPECTATION: The rule should trigger when count > {config.VELOCITY_TRANSACTION_COUNT}.")
        
        user_id = "user_v1"
        self.buffers[user_id] = CircularBuffer(capacity=10)
        
        # Add 6 transactions in last minute
        print("  > Simulating 6 historical transactions...")
        now = datetime.now()
        for i in range(6):
            txn = Transaction(
                txn_id=f"t{i}", user_id=user_id, amount=5000, 
                txn_type=TransactionType.SEND, timestamp=now - timedelta(seconds=i*10)
            )
            self.buffers[user_id].add(txn)
            
        # Test rule
        print("  > Processing 7th transaction (Trigger)...")
        txn = Transaction(
            txn_id="t_trigger", user_id=user_id, amount=5000, 
            txn_type=TransactionType.SEND, timestamp=now
        )
        
        result = self.velocity_rules.check_all(txn)
        
        v1_triggered = any(r.rule_id == "V1" and r.triggered for r in result)
        print(f"  > Rules Triggered: {[r.rule_id for r in result if r.triggered]}")
        
        self.assertTrue(v1_triggered, "Velocity Rule V1 failed to trigger on 7th transaction")
        print("[RESULT] PASS")

class TestDataGenerator(unittest.TestCase):
    def test_velocity_attack_generation(self):
        """
        TEST: Data Generator - Velocity Attack
        GOAL: Verify that synthetic data matches the patterns required by rules.
        """
        print("\n" + "="*80)
        print("[TEST] Synthetic Data Generation: Velocity Attack")
        print("DESCRIPTION: Generating a sample velocity attack to check timestamp and count properties.")
        print("EXPECTATION: Should produce >= 5 transactions within a 5-minute window.")
        
        from tests.data_generator import DataGenerator
        gen = DataGenerator()
        
        attacker_id = "attack_1"
        start_time = datetime.now()
        txns = gen.generate_velocity_attack(start_time)
        
        print(f"  > Generated {len(txns)} transactions.")
        self.assertTrue(len(txns) >= 5, "Velocity attack has too few transactions")
        
        # Check specific properties
        first_time = txns[0].timestamp
        last_time = txns[-1].timestamp
        duration = last_time - first_time
        print(f"  > Attack Duration: {duration} (limit: 5 mins)")
        
        self.assertLess(duration, timedelta(minutes=5), "Attack duration too long")
        
        for txn in txns:
            self.assertTrue(txn.is_outgoing(), f"Transaction {txn.txn_type} is not outgoing")
            
        print("[RESULT] PASS")

class TestIngestion(unittest.TestCase):
    def test_normalize_transaction(self):
        """
        TEST: JSON Ingestion and Normalization
        GOAL: Ensure raw JSON data is correctly converted to internal Transaction models.
        """
        print("\n" + "="*80)
        print("[TEST] Transaction Ingestion Normalization")
        print("DESCRIPTION: simulate receiving a raw 'SEND' transaction from MTN API.")
        print("EXPECTATION: Should return a valid Transaction object with correct Enum types.")
        
        raw_data = {
            "txn_id": "test_ingest_1",
            "user_id": "237670000000",
            "amount": 5000,
            "type": "SEND", # External format
            "timestamp": "2024-01-01T10:00:00",
            "receiver": "237690000000"
        }
        
        print(f"  > Raw Input: {raw_data}")
        txn = TransactionIngestion.normalize_transaction(raw_data, "MTN")
        
        self.assertIsNotNone(txn)
        print(f"  > Normalized Type: {txn.txn_type}")
        self.assertEqual(txn.txn_type, TransactionType.SEND)
        self.assertEqual(txn.amount, 5000)
        print("[RESULT] PASS")

        print("[RESULT] PASS")

class TestDatabaseIntegration(unittest.TestCase):
    def test_db_connection_and_crud(self):
        """
        TEST: Database Connectivity & CRUD
        GOAL: Verify PostgreSQL connection, table creation, and data persistence.
        """
        print("\n" + "="*80)
        print("[TEST] Database Integration")
        print("DESCRIPTION: Connecting to PostgreSQL, ensuring tables exist, and performing Insert/Select.")
        print("EXPECTATION: Connection successful, 'test_user_db' profile created and retrieved.")
        
        from database import DatabaseAdapter, DBAccountProfile
        
        # 1. Connect
        print("  > Connecting to Database...")
        try:
            db = DatabaseAdapter()
            db.init_db() # Ensure tables exist
            print("  > Connection & Table Init Successful.")
        except Exception as e:
            self.fail(f"Database connection failed: {e}")
            
        # 2. Insert Profile
        user_id = "test_user_db"
        print(f"  > Creating/Updating Profile for {user_id}...")
        profile_data = {
            "user_id": user_id,
            "account_created": datetime.now(),
            "risk_score": 10,
            "average_daily_transactions": 5.0
        }
        db.update_profile(profile_data)
        
        # 3. Retrieve Profile
        print("  > Retrieving Profile...")
        stored_profile = db.get_profile(user_id)
        
        self.assertIsNotNone(stored_profile)
        print(f"  > Retrieved Risk Score: {stored_profile.risk_score}")
        self.assertEqual(stored_profile.risk_score, 10)
        
        # 4. Insert Transaction
        print("  > inserting Transaction...")
        txn_id = f"db_test_txn_{datetime.now().timestamp()}"
        txn_data = {
            "txn_id": txn_id,
            "user_id": user_id,
            "amount": 5000.0,
            "txn_type": "SEND",
            "timestamp": datetime.now(),
            "decision": "ALLOW"
        }
        db.add_transaction(txn_data)
        
        # 5. Retrieve History
        print("  > Retrieving Transaction History...")
        history = db.get_recent_transactions(user_id, limit=5)
        self.assertTrue(len(history) >= 1)
        found = any(t.txn_id == txn_id for t in history)
        print(f"  > Transaction {txn_id} found in history: {found}")
        self.assertTrue(found)
        
        print("[RESULT] PASS")

class TestEndToEnd(unittest.TestCase):
    def test_pipeline_hydration(self):
        """
        TEST: End-to-End Pipeline with Hydration
        GOAL: Mimic the full flow: DB History -> Ingestion -> Profiling -> Rules -> Decision.
        """
        print("\n" + "="*80)
        print("[TEST] End-to-End Pipeline Detection")
        print("DESCRIPTION: Feed 6 historical transactions, then 1 trigger transaction through the engine.")
        print("EXPECTATION: The engine must Hydrate context and Flag/Block the final transaction.")
        
        # Initialize engine (memory only for test durability)
        engine = FraudDetectionEngine(db_adapter=None)
        
        user_id = "test_user_e2e"
        now = datetime.now()
        
        # 1. Feed 6 transactions
        print("  > Feeding 6 historical transactions into engine...")
        for i in range(6):
            txn = Transaction(
                txn_id=f"hist_{i}", user_id=user_id, amount=10000,
                txn_type=TransactionType.SEND, timestamp=now - timedelta(minutes=1)
            )
            # We must manually add to buffer here because 'process_transaction' usually handles current, 
            # effectively building history as it goes.
            engine.process_transaction(txn)
            
        # 2. Feed 7th transaction
        print("  > Feeding 7th High-Risk Transaction...")
        trigger_txn = Transaction(
                txn_id="trigger", user_id=user_id, amount=10000,
                txn_type=TransactionType.SEND, timestamp=now
        )
        
        assessment = engine.process_transaction(trigger_txn)
        
        print(f"  > Risk Score: {assessment.total_risk_score}")
        print(f"  > Rules Triggered: {[r.rule_id for r in assessment.rules_triggered]}")
        print(f"  > Final Decision: {assessment.decision}")
        
        self.assertTrue(len(assessment.rules_triggered) > 0, "No rules triggered")
        self.assertTrue(assessment.decision in [Decision.FLAG, Decision.BLOCK], "Transaction was not detected!")
        print("[RESULT] PASS")

if __name__ == '__main__':
    unittest.main(verbosity=2)
