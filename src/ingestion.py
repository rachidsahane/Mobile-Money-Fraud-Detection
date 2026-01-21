"""
Data Ingestion Layer
Normalizes incoming transactions from MTN and Orange Money to internal format
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from models import Transaction, TransactionType, Platform, Location
from datetime import datetime
from typing import Dict, Any, Optional
import config


class TransactionIngestion:
    """
    Transaction ingestion and normalization
    
    Converts platform-specific formats to internal Transaction model
    """
    
    @staticmethod
    def normalize_mtn_transaction(raw_data: Dict[str, Any]) -> Optional[Transaction]:
        """
        Normalize MTN Mobile Money transaction
        
        Args:
            raw_data: Raw transaction data from MTN
            
        Returns:
            Normalized Transaction object or None if invalid
        """
        try:
            # Map MTN transaction types to internal types
            txn_type_map = {
                "send": TransactionType.SEND,
                " receive": TransactionType.RECEIVE,
                "deposit": TransactionType.CASH_IN,
                "withdraw": TransactionType.CASH_OUT,
                "payment": TransactionType.BILL_PAYMENT
            }
            
            txn_type = txn_type_map.get(
                raw_data.get("type", "").lower(),
                TransactionType.SEND
            )
            
            # Parse location if available
            location = None
            if "location" in raw_data:
                loc_data = raw_data["location"]
                location = Location(
                    latitude=loc_data.get("lat", 0.0),
                    longitude=loc_data.get("long", 0.0),
                    city=loc_data.get("city", "Unknown"),
                    country="CM"
                )
            
            # Parse timestamp
            timestamp = raw_data.get("timestamp")
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            elif timestamp is None:
                timestamp = datetime.now()
            
            return Transaction(
                txn_id=raw_data.get("transaction_id", raw_data.get("txn_id", f"MTN_{datetime.now().timestamp()}")),
                user_id=raw_data["user_id"],
                amount=float(raw_data["amount"]),
                txn_type=txn_type,
                timestamp=timestamp,
                recipient_id=raw_data.get("recipient_id"),
                device_id=raw_data.get("device_id"),
                location=location,
                agent_id=raw_data.get("agent_id"),
                ussd_code=raw_data.get("ussd_code"),
                platform=Platform.MTN
            )
            
        except (KeyError, ValueError, TypeError) as e:
            print(f"Error normalizing MTN transaction: {e}")
            return None
    
    @staticmethod
    def normalize_orange_transaction(raw_data: Dict[str, Any]) -> Optional[Transaction]:
        """
        Normalize Orange Money transaction
        
        Args:
            raw_data: Raw transaction data from Orange
            
        Returns:
            Normalized Transaction object or None if invalid
        """
        try:
            # Map Orange transaction types to internal types
            txn_type_map = {
                "transfer": TransactionType.SEND,
                "receive": TransactionType.RECEIVE,
                "cash_in": TransactionType.CASH_IN,
                "cash_out": TransactionType.CASH_OUT,
                "bill": TransactionType.BILL_PAYMENT
            }
            
            txn_type = txn_type_map.get(
                raw_data.get("transaction_type", "").lower(),
                TransactionType.SEND
            )
            
            # Parse location if available
            location = None
            if "location" in raw_data:
                loc_data = raw_data["location"]
                location = Location(
                    latitude=loc_data.get("latitude", 0.0),
                    longitude=loc_data.get("longitude", 0.0),
                    city=loc_data.get("city", "Unknown"),
                    country="CM"
                )
            
            # Parse timestamp
            timestamp = raw_data.get("timestamp")
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            elif timestamp is None:
                timestamp = datetime.now()
            
            return Transaction(
                txn_id=raw_data.get("txn_id", f"ORANGE_{datetime.now().timestamp()}"),
                user_id=raw_data["user_id"],
                amount=float(raw_data["amount"]),
                txn_type=txn_type,
                timestamp=timestamp,
                recipient_id=raw_data.get("recipient_id"),
                device_id=raw_data.get("device_id"),
                location=location,
                agent_id=raw_data.get("agent_id"),
                ussd_code=raw_data.get("ussd_code"),
                platform=Platform.ORANGE
            )
            
        except (KeyError, ValueError, TypeError) as e:
            print(f"Error normalizing Orange transaction: {e}")
            return None
    
    @staticmethod
    def normalize_transaction(raw_data: Dict[str, Any], platform: str = "MTN") -> Optional[Transaction]:
        """
        Normalize transaction from any platform
        
        Args:
            raw_data: Raw transaction data
            platform: Platform name ("MTN" or "ORANGE")
            
        Returns:
            Normalized Transaction object or None if invalid
        """
        platform = platform.upper()
        
        if platform == "MTN":
            return TransactionIngestion.normalize_mtn_transaction(raw_data)
        elif platform == "ORANGE":
            return TransactionIngestion.normalize_orange_transaction(raw_data)
        else:
            print(f"Unknown platform: {platform}")
            return None
    
    @staticmethod
    def validate_transaction(transaction: Transaction) -> tuple[bool, str]:
        """
        Validate transaction data
        
        Args:
            transaction: Transaction to validate
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Check amount
        if transaction.amount < config.MIN_TRANSACTION_AMOUNT:
            return False, f"Amount too low: {transaction.amount} XAF"
        
        if transaction.amount > config.MAX_TRANSACTION_AMOUNT:
            return False, f"Amount too high: {transaction.amount} XAF"
        
        # Check user ID format (should be phone number)
        if not transaction.user_id or len(transaction.user_id) < 10:
            return False, f"Invalid user ID: {transaction.user_id}"
        
        # Check timestamp
        if transaction.timestamp > datetime.now():
            return False, f"Future timestamp: {transaction.timestamp}"
        
        return True, "Valid"


# Example usage and testing
if __name__ == "__main__":
    # Test MTN transaction normalization
    print("Testing MTN Transaction Normalization:")
    mtn_raw = {
        "transaction_id": "TXN_MTN_001",
        "user_id": "237670123456",
        "amount": 25000,
        "type": "send",
        "recipient_id": "237670654321",
        "device_id": "IMEI_123456789",
        "location": {"lat": 4.0511, "long": 9.7679, "city": "Douala"},
        "timestamp": "2025-01-12T14:30:45Z",
        "ussd_code": "*126#"
    }
    
    txn = TransactionIngestion.normalize_transaction(mtn_raw, "MTN")
    if txn:
        print(f"  Transaction ID: {txn.txn_id}")
        print(f"  User: {txn.user_id}")
        print(f"  Amount: {txn.amount:,.0f} XAF")
        print(f"  Type: {txn.txn_type.value}")
        print(f"  Platform: {txn.platform.value}")
        
        # Validate
        is_valid, message = TransactionIngestion.validate_transaction(txn)
        print(f"  Valid: {is_valid} - {message}")
    
    # Test Orange transaction normalization
    print("\nTesting Orange Transaction Normalization:")
    orange_raw = {
        "txn_id": "TXN_ORANGE_001",
        "user_id": "237690123456",
        "amount": 15000,
        "transaction_type": "transfer",
        "recipient_id": "237690654321",
        "device_id": "DEVICE_456",
        "location": {"latitude": 3.8480, "longitude": 11.5021, "city": "Yaoundé"},
        "timestamp": "2025-01-12T15:00:00Z"
    }
    
    txn = TransactionIngestion.normalize_transaction(orange_raw, "ORANGE")
    if txn:
        print(f"  Transaction ID: {txn.txn_id}")
        print(f"  User: {txn.user_id}")
        print(f"  Amount: {txn.amount:,.0f} XAF")
        print(f"  Type: {txn.txn_type.value}")
        print(f"  Platform: {txn.platform.value}")
