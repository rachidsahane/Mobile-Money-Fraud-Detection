"""
Data models for Mobile Money Fraud Detection System
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict
from enum import Enum
import math


class TransactionType(Enum):
    """Transaction types in mobile money systems"""
    SEND = "SEND"
    RECEIVE = "RECEIVE"
    CASH_IN = "CASH_IN"
    CASH_OUT = "CASH_OUT"
    BILL_PAYMENT = "BILL_PAYMENT"


class Platform(Enum):
    """Mobile money platforms"""
    MTN = "MTN"
    ORANGE = "ORANGE"


class Decision(Enum):
    """Fraud detection decisions"""
    ALLOW = "ALLOW"
    FLAG = "FLAG"
    BLOCK = "BLOCK"


@dataclass
class Location:
    """Geographic location data"""
    latitude: float
    longitude: float
    city: str
    country: str = "CM"  # Cameroon
    
    def distance_to(self, other: 'Location') -> float:
        """
        Calculate distance in kilometers using Haversine formula
        
        Args:
            other: Another location
            
        Returns:
            Distance in kilometers
        """
        # Earth radius in kilometers
        R = 6371.0
        
        # Convert to radians
        lat1 = math.radians(self.latitude)
        lon1 = math.radians(self.longitude)
        lat2 = math.radians(other.latitude)
        lon2 = math.radians(other.longitude)
        
        # Haversine formula
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat / 2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c


@dataclass
class Transaction:
    """Mobile money transaction model"""
    txn_id: str
    user_id: str
    amount: float
    txn_type: TransactionType
    timestamp: datetime
    
    # Optional fields
    recipient_id: Optional[str] = None
    device_id: Optional[str] = None
    location: Optional[Location] = None
    agent_id: Optional[str] = None
    ussd_code: Optional[str] = None
    platform: Platform = Platform.MTN
    
    @property
    def timestamp_ms(self) -> int:
        """Get timestamp in milliseconds"""
        return int(self.timestamp.timestamp() * 1000)
    
    def is_outgoing(self) -> bool:
        """Check if transaction is outgoing (debit)"""
        return self.txn_type in [TransactionType.SEND, TransactionType.CASH_OUT, TransactionType.BILL_PAYMENT]
    
    def is_incoming(self) -> bool:
        """Check if transaction is incoming (credit)"""
        return self.txn_type in [TransactionType.RECEIVE, TransactionType.CASH_IN]


@dataclass
class AccountProfile:
    """User account profile with behavioral baselines"""
    user_id: str
    account_created: datetime
    risk_score: int = 0
    typical_locations: List[str] = field(default_factory=list)
    device_history: List[str] = field(default_factory=list)
    
    # Behavioral baselines
    average_daily_transactions: float = 0.0
    average_transaction_amount: float = 0.0
    total_transaction_volume_30d: float = 0.0
    last_transaction_time: Optional[datetime] = None
    
    # Account status
    is_agent: bool = False
    is_business: bool = False
    is_blacklisted: bool = False
    
    @property
    def account_age_days(self) -> int:
        """Calculate account age in days"""
        return (datetime.now() - self.account_created).days
    
    def is_new_account(self, threshold_days: int = 7) -> bool:
        """Check if account is new"""
        return self.account_age_days < threshold_days


@dataclass
class RuleResult:
    """Result of a single fraud detection rule"""
    rule_id: str
    score: int
    reason: str
    triggered: bool = True


@dataclass
class RiskAssessment:
    """Complete risk assessment for a transaction"""
    txn_id: str
    total_risk_score: int
    rules_triggered: List[RuleResult] = field(default_factory=list)
    decision: Decision = Decision.ALLOW
    processing_time_ms: float = 0.0
    
    # Detailed check results
    checks_performed: Dict[str, str] = field(default_factory=dict)
    
    def add_rule_result(self, rule: RuleResult):
        """Add a triggered rule to the assessment"""
        if rule.triggered:
            self.rules_triggered.append(rule)
            self.total_risk_score += rule.score
    
    def finalize_decision(self, flag_threshold: int = 70, block_threshold: int = 100):
        """Determine final decision based on total risk score"""
        if self.total_risk_score >= block_threshold:
            self.decision = Decision.BLOCK
        elif self.total_risk_score >= flag_threshold:
            self.decision = Decision.FLAG
        else:
            self.decision = Decision.ALLOW


@dataclass
class DeviceInfo:
    """Device information"""
    device_id: str
    associated_accounts: List[str] = field(default_factory=list)
    first_seen: datetime = field(default_factory=datetime.now)
    last_seen: datetime = field(default_factory=datetime.now)
    transaction_count: int = 0
    flagged: bool = False
