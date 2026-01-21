"""
Configuration file for Mobile Money Fraud Detection System
Cameroon-specific parameters for MTN and Orange Money
"""

# Bloom Filter Configuration
BLOOM_FILTER_SIZE = 500_000  # bits
BLOOM_FILTER_HASH_COUNT = 7
BLOOM_FILTER_EXPECTED_ELEMENTS = 50_000

# Circular Buffer Configuration
CIRCULAR_BUFFER_SIZE = 20  # transactions per account
TRANSACTION_WINDOW_MINUTES = 30  # maximum window for velocity checks

# Hash Table Configuration
HASH_TABLE_INITIAL_CAPACITY = 100_000  # accounts

# Graph Configuration
GRAPH_MAX_TRAVERSAL_DEPTH = 3  # hops for fraud ring detection
GRAPH_BRANCHING_FACTOR = 50  # average connections per node

# Risk Score Thresholds
RISK_THRESHOLD_FLAG = 70  # Flag for review
RISK_THRESHOLD_BLOCK = 100  # Block immediately

# Performance Configuration
MAX_TRANSACTIONS_PER_SECOND = 1000
MAX_LATENCY_MS = 100
QUEUE_CAPACITY = 100_000

# Cameroon-Specific Constants
CURRENCY = "XAF"
MIN_TRANSACTION_AMOUNT = 100  # XAF
MAX_TRANSACTION_AMOUNT = 2_000_000  # XAF (~$3,300 USD)
TYPICAL_TRANSACTION_RANGE = (1_000, 100_000)  # XAF

# MTN Mobile Money Prefixes (Cameroon)
MTN_PREFIXES = ["67", "650", "651", "652", "653", "654"]

# Orange Money Prefixes (Cameroon)
ORANGE_PREFIXES = ["69", "655", "656", "657", "658", "659"]

# Major Cities (for location analysis)
MAJOR_CITIES = {
    "Douala": {"lat": 4.0511, "lon": 9.7679},
    "Yaoundé": {"lat": 3.8480, "lon": 11.5021},
    "Bafoussam": {"lat": 5.4781, "lon": 10.4177},
    "Bamenda": {"lat": 5.9597, "lon": 10.1463},
    "Garoua": {"lat": 9.3013, "lon": 13.3974},
}

# Time Configuration
TIMEZONE = "Africa/Douala"  # WAT (UTC+1)
NIGHT_TIME_START = 0  # 00:00
NIGHT_TIME_END = 5  # 05:00

# Velocity Attack Thresholds
VELOCITY_TRANSACTION_COUNT = 5
VELOCITY_TIME_WINDOW_MINUTES = 5
VELOCITY_AMOUNT_THRESHOLD = 50_000  # XAF

# Mule Account Thresholds
MULE_NEW_ACCOUNT_DAYS = 7
MULE_LARGE_TRANSACTION = 30_000  # XAF
MULE_PASSTHROUGH_PERCENTAGE = 85  # % of incoming amount
MULE_PASSTHROUGH_TIME_MINUTES = 5

# Account Takeover Thresholds
TAKEOVER_HIGH_VALUE_AMOUNT = 25_000  # XAF
TAKEOVER_IMPOSSIBLE_DISTANCE_KM = 50
TAKEOVER_IMPOSSIBLE_TIME_MINUTES = 15
TAKEOVER_UNUSUAL_DISTANCE_KM = 100

# Agent Configuration
AGENT_DISTANCE_THRESHOLD_KM = 5
AGENT_HOPPING_COUNT = 3
AGENT_HOPPING_TIME_MINUTES = 30

# False Positive Scenarios (exclusions)
EXCLUDE_AGENT_ACCOUNTS = True  # Don't flag legitimate agent activity
EXCLUDE_BUSINESS_ACCOUNTS = True  # Whitelist known business accounts
