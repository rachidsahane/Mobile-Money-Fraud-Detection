"""
Main Entry Point for Mobile Money Fraud Detection System
Demonstrates the complete fraud detection pipeline:
1. Benchmark: Internal synthetic data
2. Server: Flask Web Interface
3. JSON File: Process external JSON file
"""
import sys
from pathlib import Path
import argparse

# Add src directory to path
sys.path.append(str(Path(__file__).parent / "src"))
sys.path.append(str(Path(__file__).parent / "tests"))

from detection_pipeline import FraudDetectionEngine
from models import Decision
from tests.data_generator import DataGenerator
from datetime import datetime
import time
import config

def print_banner():
    """Print application banner"""
    print("=" * 80)
    print(" " * 20 + "MOBILE MONEY FRAUD DETECTION SYSTEM")
    print(" " * 25 + "Cameroon MTN & Orange Money")
    print("=" * 80)
    print()

def print_transaction_result(txn, assessment, verbose=False):
    """Print transaction assessment result"""
    decision_symbol = {
        Decision.ALLOW: "[OK]",
        Decision.FLAG: "[!!]",
        Decision.BLOCK: "[XX]"
    }
    symbol = decision_symbol.get(assessment.decision, "[??]")
    print(f"[{symbol}] {txn.txn_id} | {txn.user_id} | {txn.amount:>10,.0f} XAF | "
          f"Score: {assessment.total_risk_score:>3d} | {assessment.decision.value:>6s} | "
          f"{assessment.processing_time_ms:>5.2f}ms")
    if verbose and assessment.rules_triggered:
        for rule in assessment.rules_triggered:
            print(f"    [{rule.rule_id}] +{rule.score:>2d} - {rule.reason}")

def run_benchmark(engine: FraudDetectionEngine, transactions: list, verbose: bool = False):
    """Run benchmark with provided transactions"""
    print(f"Processing {len(transactions)} transactions...\n")
    print(f"{'Status':<6} {'Transaction ID':<20} {'User ID':<15} {'Amount':>12} {'Score':>7} {'Decision':>8} {'Latency':>8}")
    print("-" * 95)
    
    start_time = time.time()
    blocked_count = 0
    flagged_count = 0
    allowed_count = 0
    latencies = []
    
    for txn in transactions:
        assessment = engine.process_transaction(txn)
        latencies.append(assessment.processing_time_ms)
        if assessment.decision == Decision.BLOCK:
            blocked_count += 1
            if verbose or blocked_count <= 5:
                print_transaction_result(txn, assessment, verbose)
        elif assessment.decision == Decision.FLAG:
            flagged_count += 1
            if verbose and flagged_count <= 5:
                print_transaction_result(txn, assessment, verbose)
        else:
            allowed_count += 1
            
    end_time = time.time()
    total_time = end_time - start_time
    avg_latency = sum(latencies) / len(latencies) if latencies else 0
    tps = len(transactions) / total_time if total_time > 0 else 0
    
    print("\n" + "=" * 80)
    print("PERFORMANCE RESULTS")
    print("=" * 80)
    print(f"Total Transactions: {len(transactions):,}")
    print(f"Processing Time:    {total_time:.2f}s")
    print(f"Throughput:         {tps:.1f} TPS")
    print(f"Average Latency:    {avg_latency:.2f} ms")
    print(f"Blocked:            {blocked_count} ({blocked_count/len(transactions)*100:.1f}%)")
    print(f"Flagged:            {flagged_count} ({flagged_count/len(transactions)*100:.1f}%)")
    
    if avg_latency < config.MAX_LATENCY_MS:
        print(f"[PASS] Latency ({avg_latency:.2f}ms) < {config.MAX_LATENCY_MS}ms")
    else:
        print(f"[FAIL] Latency ({avg_latency:.2f}ms) > {config.MAX_LATENCY_MS}ms")

def main():
    parser = argparse.ArgumentParser(description="Mobile Money Fraud Detection System")
    parser.add_argument('--mode', choices=['json_file', 'server', 'benchmark'], default='json_file', help='Run mode')
    parser.add_argument('--file', help='JSON file path', default='transactions.json')
    parser.add_argument('--simulate', action='store_true', help='Run background traffic simulation')
    parser.add_argument('--reset', action='store_true', help='Reset database (clear all data) on startup')
    args = parser.parse_args()

    print_banner()
    
    # Initialize Engine with Database Adapter
    print("Initializing Fraud Detection Engine...")
    from src.database import DatabaseAdapter
    
    # Attempt to connect to DB
    db_adapter = None
    try:
        db_adapter = DatabaseAdapter()
        if args.reset:
            print(">> RESETTING DATABASE: Clearing all data...")
            db_adapter.reset_db()
        else:
            db_adapter.init_db()
        print("Connected to PostgreSQL database.")
    except Exception as e:
        print(f"Warning: Could not connect to database ({e}). Running in memory-only mode.")
    
    engine = FraudDetectionEngine(db_adapter=db_adapter)
    
    if args.mode == 'server':
        print("Starting Web Interface...")
        from src.app import app
        # Inject engine/db into app context if needed or rely on app.py's global
        
        if args.simulate:
            print(">> Background Simulation: ENABLED")
            import threading
            import requests
            import json
            import random
            
            def simulate_traffic():
                print("   Simulation thread waiting for server startup...")
                time.sleep(3) # Wait for Flask to start
                print("   Simulation started. Sending transactions...")
                API_URL = "http://localhost:5000/api/analyze"
                
                while True:
                    try:
                        txn = {
                            "txn_id": f"LIVE_{int(time.time()*1000)}",
                            "user_id": f"2376{random.randint(50, 99)}{random.randint(100000, 999999)}",
                            "amount": random.randint(500, 100000),
                            "type": "SEND",
                            "timestamp": datetime.now().isoformat(),
                            "platform": "MTN"
                        }
                        # Occasional fraud (20%)
                        if random.random() < 0.2:
                            txn['amount'] = 2000000 
                        
                        requests.post(API_URL, json=txn)
                        time.sleep(random.uniform(0.5, 2.0))
                    except Exception as e:
                        print(f"   Simulation error: {e}")
                        time.sleep(5)
            
            sim_thread = threading.Thread(target=simulate_traffic, daemon=True)
            sim_thread.start()
            
        app.run(host='0.0.0.0', port=5000)
        return

    # Load Blacklist
    blacklisted_accounts = ["237670FRAUD001", "237670FRAUD002"]
    for acc in blacklisted_accounts:
        engine.add_to_blacklist(acc)

    transactions = []
    
    if args.mode == 'json_file':
        print(f"Reading from {args.file}...")
        from src.json_loader import JsonDataLoader
        from src.ingestion import TransactionIngestion
        import os
        
        if not os.path.exists(args.file):
            print(f"Error: File {args.file} not found. Please run 'python generate_data.py' first.")
            return

        loader = JsonDataLoader(args.file)
        raw_txns = loader.load_and_sort()
        
        print(f"Ingesting {len(raw_txns)} transactions...")
        for item in raw_txns:
            platform = item.get('platform', 'MTN')
            txn = TransactionIngestion.normalize_transaction(item, platform)
            if txn:
                transactions.append(txn)
        
    elif args.mode == 'benchmark':
         # ... existing benchmark code ...
         pass

    if transactions:
         run_benchmark(engine, transactions, verbose=True)


if __name__ == "__main__":
    main()
