"""
Synthetic Data Generator for Testing
Generates realistic Cameroon mobile money transactions with fraud scenarios
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from models import Transaction, TransactionType, Platform, Location
from datetime import datetime, timedelta
from typing import List
import random
import config


class DataGenerator:
    """
    Generate synthetic mobile money transactions
    
    Creates:
    - Legitimate transactions (80%)
    - Velocity attacks (8%)
    - Mule accounts (7%)
    - Account takeovers (5%)
    """
    
    def __init__(self, seed: int = 42):
        """
        Initialize data generator
        
        Args:
            seed: Random seed for reproducibility
        """
        random.seed(seed)
        self.transaction_counter = 0
        
        # Cameroon cities with coordinates
        self.cities = {
            "Douala": {"lat": 4.0511, "lon": 9.7679},
            "Yaoundé": {"lat": 3.8480, "lon": 11.5021},
            "Bafoussam": {"lat": 5.4781, "lon": 10.4177},
            "Bamenda": {"lat": 5.9597, "lon": 10.1463},
            "Garoua": {"lat": 9.3013, "lon": 13.3974},
        }
    
    def _generate_phone_number(self, platform: str = "MTN") -> str:
        """Generate realistic Cameroon phone number"""
        if platform == "MTN":
            prefix = random.choice(config.MTN_PREFIXES)
        else:
            prefix = random.choice(config.ORANGE_PREFIXES)
        
        suffix = ''.join([str(random.randint(0, 9)) for _ in range(6)])
        return f"237{prefix}{suffix}"
    
    def _generate_location(self) -> Location:
        """Generate random location in Cameroon"""
        city_name = random.choice(list(self.cities.keys()))
        city_data = self.cities[city_name]
        
        # Add small random offset
        lat = city_data["lat"] + random.uniform(-0.1, 0.1)
        lon = city_data["lon"] + random.uniform(-0.1, 0.1)
        
        return Location(lat, lon, city_name, "CM")
    
    def _generate_device_id(self) -> str:
        """Generate device ID"""
        return f"DEVICE_{random.randint(100000, 999999)}"
    
    def generate_legitimate_transaction(self, base_time: datetime = None) -> Transaction:
        """
        Generate a legitimate transaction
        
        Args:
            base_time: Base timestamp (default: now)
            
        Returns:
            Transaction object
        """
        if base_time is None:
            base_time = datetime.now()
        
        self.transaction_counter += 1
        platform = random.choice(["MTN", "ORANGE"])
        
        # Normal amounts (1,000 - 100,000 XAF)
        amount = random.randint(1000, 100000)
        
        # Random transaction type (mostly sends and receives)
        txn_type = random.choices(
            [TransactionType.SEND, TransactionType.RECEIVE, TransactionType.CASH_OUT, TransactionType.CASH_IN],
            weights=[40, 40, 15, 5]
        )[0]
        
        # During normal business hours (6 AM - 10 PM)
        hour = random.randint(6, 22)
        minute = random.randint(0, 59)
        timestamp = base_time.replace(hour=hour, minute=minute, second=random.randint(0, 59))
        
        return Transaction(
            txn_id=f"TXN_{self.transaction_counter:08d}",
            user_id=self._generate_phone_number(platform),
            amount=amount,
            txn_type=txn_type,
            timestamp=timestamp,
            recipient_id=self._generate_phone_number(platform) if txn_type in [TransactionType.SEND, TransactionType.RECEIVE] else None,
            device_id=self._generate_device_id(),
            location=self._generate_location(),
            platform=Platform.MTN if platform == "MTN" else Platform.ORANGE
        )
    
    def generate_velocity_attack(self, base_time: datetime = None) -> List[Transaction]:
        """
        Generate velocity attack scenario
        
        Characteristics:
        - 6-8 rapid sends in 3-5 minutes
        - Amounts: 10,000-20,000 XAF each
        - Different recipients
        - Often at night
        
        Args:
            base_time: Base timestamp
            
        Returns:
            List of transactions representing attack
        """
        if base_time is None:
            base_time = datetime.now()
        
        # Night-time (1 AM - 4 AM)
        attack_time = base_time.replace(hour=random.randint(1, 4), minute=random.randint(0, 59))
        
        attacker_id = self._generate_phone_number()
        device_id = self._generate_device_id()
        location = self._generate_location()
        
        num_transactions = random.randint(6, 8)
        transactions = []
        
        for i in range(num_transactions):
            self.transaction_counter += 1
            
            # Spread over 3-5 minutes
            timestamp = attack_time + timedelta(seconds=random.randint(0, 300))
            
            txn = Transaction(
                txn_id=f"TXN_VELOCITY_{self.transaction_counter:08d}",
                user_id=attacker_id,
                amount=random.randint(10000, 20000),
                txn_type=TransactionType.SEND,
                timestamp=timestamp,
                recipient_id=self._generate_phone_number(),
                device_id=device_id,
                location=location
            )
            transactions.append(txn)
        
        return transactions
    
    def generate_mule_account(self, base_time: datetime = None) -> List[Transaction]:
        """
        Generate mule account scenario
        
        Characteristics:
        - New account (< 7 days)
        - Receives money, immediately sends out 85-90%
        - Repeats 3-5 times
        
        Args:
            base_time: Base timestamp
            
        Returns:
            List of transactions (alternating receive/send)
        """
        if base_time is None:
            base_time = datetime.now()
        
        mule_account = self._generate_phone_number()
        device_id = self._generate_device_id()
        location = self._generate_location()
        
        num_cycles = random.randint(3, 5)
        transactions = []
        
        current_time = base_time
        
        for i in range(num_cycles):
            # Receive transaction
            incoming_amount = random.randint(30000, 80000)
            self.transaction_counter += 1
            
            receive_txn = Transaction(
                txn_id=f"TXN_MULE_IN_{self.transaction_counter:08d}",
                user_id=mule_account,
                amount=incoming_amount,
                txn_type=TransactionType.RECEIVE,
                timestamp=current_time,
                recipient_id=self._generate_phone_number(),  # Source
                device_id=device_id,
                location=location
            )
            transactions.append(receive_txn)
            
            # Send out 85-90% within 2-5 minutes
            passthrough_percentage = random.uniform(85, 90)
            outgoing_amount = incoming_amount * (passthrough_percentage / 100)
            current_time += timedelta(minutes=random.randint(2, 5))
            self.transaction_counter += 1
            
            send_txn = Transaction(
                txn_id=f"TXN_MULE_OUT_{self.transaction_counter:08d}",
                user_id=mule_account,
                amount=outgoing_amount,
                txn_type=TransactionType.SEND,
                timestamp=current_time,
                recipient_id=self._generate_phone_number(),  # Destination (often same account)
                device_id=device_id,
                location=location
            )
            transactions.append(send_txn)
            
            # Random gap before next cycle
            current_time += timedelta(minutes=random.randint(10, 30))
        
        return transactions
    
    def generate_account_takeover(self, base_time: datetime = None) -> List[Transaction]:
        """
        Generate account takeover scenario
        
        Characteristics:
        - Normal activity from Device A in City A
        - Sudden switch to Device B in City B (far apart)
        - High-value withdrawals
        
        Args:
            base_time: Base timestamp
            
        Returns:
            List of transactions showing takeover
        """
        if base_time is None:
            base_time = datetime.now()
        
        victim_id = self._generate_phone_number()
        legitimate_device = self._generate_device_id()
        fraudster_device = self._generate_device_id()
        
        # Victim's normal location (Douala)
        victim_location = Location(4.0511, 9.7679, "Douala", "CM")
        
        # Fraudster's location (Yaoundé - 250km away)
        fraudster_location = Location(3.8480, 11.5021, "Yaoundé", "CM")
        
        transactions = []
        
        # Normal transaction 30 minutes ago
        self.transaction_counter += 1
        normal_time = base_time - timedelta(minutes=30)
        
        normal_txn = Transaction(
            txn_id=f"TXN_NORMAL_{self.transaction_counter:08d}",
            user_id=victim_id,
            amount=5000,
            txn_type=TransactionType.SEND,
            timestamp=normal_time,
            recipient_id=self._generate_phone_number(),
            device_id=legitimate_device,
            location=victim_location
        )
        transactions.append(normal_txn)
        
        # Takeover: 10 minutes later, new device in different city
        takeover_time = base_time - timedelta(minutes=20)
        
        # Multiple high-value withdrawals
        for i in range(3):
            self.transaction_counter += 1
            
            takeover_txn = Transaction(
                txn_id=f"TXN_TAKEOVER_{self.transaction_counter:08d}",
                user_id=victim_id,
                amount=random.randint(40000, 80000),
                txn_type=TransactionType.CASH_OUT,
                timestamp=takeover_time + timedelta(minutes=i*3),
                device_id=fraudster_device,
                location=fraudster_location,
                agent_id=f"AGENT_{random.randint(10000, 99999)}"
            )
            transactions.append(takeover_txn)
        
        return transactions
    
    def generate_mixed_dataset(
        self,
        total_transactions: int = 1000,
        fraud_ratio: dict = None
    ) -> List[Transaction]:
        """
        Generate mixed dataset with fraud and legitimate transactions
        
        Args:
            total_transactions: Total number of transactions
            fraud_ratio: Dictionary with fraud type percentages
            
        Returns:
            List of all transactions
        """
        if fraud_ratio is None:
            fraud_ratio = {
                "legitimate": 80,
                "velocity": 8,
                "mule": 7,
                "takeover": 5
            }
        
        all_transactions = []
        base_time = datetime.now() - timedelta(days=1)  # Start from yesterday
        
        # Calculate counts
        legitimate_count = int(total_transactions * fraud_ratio["legitimate"] / 100)
        velocity_count = int(total_transactions * fraud_ratio["velocity"] / 100)
        mule_count = int(total_transactions * fraud_ratio["mule"] / 100)
        takeover_count = int(total_transactions * fraud_ratio["takeover"] / 100)
        
        # Generate legitimate transactions
        for i in range(legitimate_count):
            txn = self.generate_legitimate_transaction(base_time + timedelta(minutes=i*2))
            all_transactions.append(txn)
        
        # Generate velocity attacks (each attack = ~7 transactions)
        num_velocity_attacks = velocity_count // 7
        for i in range(num_velocity_attacks):
            attack_txns = self.generate_velocity_attack(base_time + timedelta(hours=i*2))
            all_transactions.extend(attack_txns)
        
        # Generate mule accounts (each account = ~8 transactions)
        num_mule_accounts = mule_count // 8
        for i in range(num_mule_accounts):
            mule_txns = self.generate_mule_account(base_time + timedelta(hours=i*3))
            all_transactions.extend(mule_txns)
        
        # Generate account takeovers (each takeover = ~4 transactions)
        num_takeovers = takeover_count // 4
        for i in range(num_takeovers):
            takeover_txns = self.generate_account_takeover(base_time + timedelta(hours=i*4))
            all_transactions.extend(takeover_txns)
        
        # Shuffle to mix fraud with legitimate
        # random.shuffle(all_transactions) # <-- This broke temporal patterns
        
        # Sort by timestamp to simulate real-time stream correctly
        all_transactions.sort(key=lambda x: x.timestamp)
        
        return all_transactions

    def save_to_json(self, transactions: List[Transaction], filename: str):
        """Save transactions to JSON file"""
        import json
        
        data = []
        for txn in transactions:
            item = {
                "txn_id": txn.txn_id,
                "user_id": txn.user_id,
                "amount": txn.amount,
                "type": txn.txn_type.value, # external format often uses 'type'
                "timestamp": txn.timestamp.isoformat(),
                "recipient_id": txn.recipient_id,
                "device_id": txn.device_id,
                "platform": txn.platform.value if hasattr(txn, 'platform') else "MTN",
                "ussd_code": txn.ussd_code,
                "agent_id": txn.agent_id
            }
            if txn.location:
                item["location"] = {
                    "lat": txn.location.latitude,
                    "long": txn.location.longitude,
                    "city": txn.location.city
                }
            data.append(item)
            
        with open(filename, 'w') as f:
            json.dump({"transactions": data}, f, indent=2)
        print(f"Saved {len(transactions)} transactions to {filename}")


# Example usage and testing
if __name__ == "__main__":
    print("Generating test data...")
    generator = DataGenerator(seed=42)
    
    print("\n1. Legitimate Transaction:")
    legit = generator.generate_legitimate_transaction()
    print(f"   {legit.txn_id}: {legit.user_id} → {legit.amount:,.0f} XAF ({legit.location.city})")
    
    print("\n2. Velocity Attack (6 rapid sends):")
    velocity = generator.generate_velocity_attack()
    print(f"   Attacker: {velocity[0].user_id}")
    for txn in velocity:
        print(f"   {txn.timestamp.strftime('%H:%M:%S')}: {txn.amount:,.0f} XAF → {txn.recipient_id}")
    
    print("\n3. Mule Account (receive-send pattern):")
    mule = generator.generate_mule_account()
    print(f"   Mule Account: {mule[0].user_id}")
    for i in range(0, len(mule), 2):
        if i+1 < len(mule):
            in_txn = mule[i]
            out_txn = mule[i+1]
            passthrough_pct = (out_txn.amount / in_txn.amount * 100) if in_txn.amount > 0 else 0
            print(f"   Received {in_txn.amount:,.0f} → Sent {out_txn.amount:,.0f} ({passthrough_pct:.1f}%)")
    
    print("\n4. Account Takeover:")
    takeover = generator.generate_account_takeover()
    print(f"   Victim: {takeover[0].user_id}")
    for txn in takeover:
        print(f"   {txn.device_id[:15]}... @ {txn.location.city}: {txn.amount:,.0f} XAF")
    
    print("\n5. Generating mixed dataset (100 transactions):")
    dataset = generator.generate_mixed_dataset(100)
    print(f"   Total transactions generated: {len(dataset)}")
