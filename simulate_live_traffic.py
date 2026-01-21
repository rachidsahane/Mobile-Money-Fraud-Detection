"""
Simulate Live Traffic
Sends transactions to the running API server (localhost:5000)
"""
import requests
import json
import time
import random
from datetime import datetime

API_URL = "http://localhost:5000/api/analyze"

def generate_transaction():
    return {
        "txn_id": f"LIVE_{int(time.time()*1000)}",
        "user_id": f"2376{random.randint(50, 99)}{random.randint(100000, 999999)}",
        "amount": random.randint(500, 100000),
        "type": "SEND",
        "timestamp": datetime.now().isoformat(),
        "platform": "MTN"
    }

def main():
    print("Simulating live traffic to " + API_URL)
    count = 0
    while True:
        txn = generate_transaction()
        # Occasional fraud
        if random.random() < 0.2:
            txn['amount'] = 2000000 # High amount
            print(f"Sending FRAUD check: {txn['txn_id']}")
        else:
            print(f"Sending normal: {txn['txn_id']}")
            
        try:
            resp = requests.post(API_URL, json=txn)
            print(f"Status: {resp.status_code} | Decision: {resp.json().get('decision')}")
        except Exception as e:
            print(f"Error: {e}")
            
        time.sleep(1)
        count += 1
        if count >= 20: break

if __name__ == "__main__":
    main()
