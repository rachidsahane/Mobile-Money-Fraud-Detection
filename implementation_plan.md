# Mobile Money Fraud Detection System - Implementation Plan

Comprehensive implementation of an academic prototype demonstrating how specialized data structures solve real-world fraud detection challenges in Cameroon's mobile money context (MTN and Orange Money).

## User Review Required

> [!IMPORTANT]
> **Performance Requirements**
> - System must handle **≥1,000 transactions per second**
> - Latency must be **<100ms per transaction**
> - False Positive Rate (FPR) target: **<5%**

> [!NOTE]
> **Development Approach**
> - Pure Python implementation using standard libraries (NumPy, Pandas, NetworkX)
> - Focus on demonstrating data structure efficiency and time/space complexity
> - Memory-resident architecture for low-latency processing
> - Comprehensive testing with synthetic Cameroon-specific transaction data

## Proposed Changes

### Core Data Structures Module

Implementation of the six key data structures with optimized time and space complexity.

#### [NEW] [bloom_filter.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/bloom_filter.py)

**Purpose**: Probabilistic blacklist checking with O(k) lookup time and minimal memory footprint

**Features**:
- Bit array implementation (500,000 bits ≈ 62.5 KB)
- 7 hash functions for optimal false positive rate (~0.01%)
- Support for 50,000+ blacklisted entities (accounts, devices, phone numbers)
- Methods: `add()`, `contains()`, `false_positive_rate()`

**Fraud Application**: Instant blacklist screening before expensive analysis

---

#### [NEW] [circular_buffer.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/circular_buffer.py)

**Purpose**: Fixed-size sliding window for velocity detection with O(1) insertion and O(n) time-window queries

**Features**:
- Fixed capacity (20 transactions per account)
- Automatic overwrite of oldest entries
- Timestamp-based window queries
- Memory: ~100 bytes per transaction × 20 = 2 KB per account

**Fraud Application**: Detect "X transactions in Y minutes" patterns efficiently

---

#### [NEW] [hash_tables.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/hash_tables.py)

**Purpose**: O(1) lookup for account profiles, device mappings, and risk scores

**Features**:
- `AccountProfileTable`: Store account metadata (creation date, typical behavior, risk score)
- `DeviceMappingTable`: Track device-to-account relationships
- `RiskScoreCache`: Temporary storage for transaction risk assessments
- Total memory budget: ~65 MB for 100,000 accounts

**Fraud Application**: Instant profile retrieval for all detection rules

---

#### [NEW] [fraud_graph.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/fraud_graph.py)

**Purpose**: Model relationships between accounts, devices, and agents using adjacency list representation

**Features**:
- Nodes: Accounts, Devices, Agents (160,000 nodes total)
- Edges: Transactions, device associations (~650,000 edges)
- Depth-limited BFS (2-3 hops) for real-time fraud ring detection
- Algorithms: connected components, shared device detection, money flow tracing

**Fraud Application**: Detect coordinated mule networks and shared compromised devices

---

#### [NEW] [trie.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/trie.py)

**Purpose**: O(L) pattern matching for suspicious USSD codes and transaction sequences

**Features**:
- Store 500+ known fraudulent USSD patterns
- Store 100+ suspicious transaction sequences (e.g., "SSSSS" = rapid sends)
- Store 200+ fake agent code patterns
- Memory: ~400 KB with prefix sharing

**Fraud Application**: Instantly detect known fraud patterns and phishing attempts

---

#### [NEW] [transaction_queue.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/data_structures/transaction_queue.py)

**Purpose**: FIFO queue for async transaction processing (capacity: 100,000)

**Features**:
- Non-blocking enqueue/dequeue operations
- Support for multi-threaded workers
- Overflow handling with circuit breaker pattern

**Fraud Application**: Buffer incoming transactions to prevent system blocking under load

---

### Fraud Detection Rules

Implementation of 16 detection rules across three fraud types.

#### [NEW] [velocity_rules.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/rules/velocity_rules.py)

**Rules Implemented**:
- **V1**: Transaction count threshold (>5 in 5 minutes) → +40 points
- **V2**: Amount velocity (>50,000 XAF in 10 minutes) → +35 points
- **V3**: Recipient diversity (>4 new recipients in 5 minutes) → +30 points
- **V4**: Night-time activity (00:00-05:00, >3 in 15 minutes) → +25 points
- **V5**: Agent hopping (>3 agents >5km apart in 30 minutes) → +45 points

**Dependencies**: Circular Buffer, Hash Tables

---

#### [NEW] [mule_rules.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/rules/mule_rules.py)

**Rules Implemented**:
- **M1**: Pass-through velocity (out within 5 min, ≥85% of in) → +50 points
- **M2**: New account large transaction (<7 days, >30,000 XAF) → +55 points
- **M3**: Funnel pattern (>3 sources, consolidated outflow) → +60 points
- **M4**: Zero balance maintenance (consistent <1,000 XAF) → +45 points
- **M5**: Minimal transaction history (sudden 10x spike) → +40 points

**Dependencies**: Hash Tables, Circular Buffer

---

#### [NEW] [takeover_rules.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/rules/takeover_rules.py)

**Rules Implemented**:
- **T1**: New device + high-value transaction (>25,000 XAF) → +65 points
- **T2**: Geographic impossibility (>50km in 15 minutes) → +70 points
- **T3**: Failed login → success from new device → +60 points
- **T4**: Settings change + transaction within 15 minutes → +75 points
- **T5**: Unusual location (>100km from typical areas) → +40 points
- **T6**: Device switching pattern → +55 points

**Dependencies**: Hash Tables, Graph

---

### Detection Engine

Core processing pipeline that orchestrates all data structures and rules.

#### [NEW] [models.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/models.py)

**Data Classes**:
- `Transaction`: Input transaction model with validation
- `AccountProfile`: User profile with behavioral baselines
- `RiskAssessment`: Output with score, triggered rules, and decision
- `Location`: Geographic data with distance calculation utilities

---

#### [NEW] [ingestion.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/ingestion.py)

**Responsibilities**:
- Normalize MTN/Orange Money formats to internal standard
- Validate required fields and data types
- Add metadata (timestamp_ms, normalized transaction types)
- Feed validated transactions into processing queue

---

#### [NEW] [detection_pipeline.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/detection_pipeline.py)

**Processing Flow**:
1. **Blacklist Check**: Bloom filter screening (O(k))
2. **Profile Lookup**: Hash table retrieval (O(1))
3. **Velocity Analysis**: Circular buffer queries (O(20))
4. **Pattern Matching**: Trie search (O(L))
5. **Relationship Analysis**: Graph depth-limited BFS (O(b^d))
6. **Risk Calculation**: Sum all triggered rule scores
7. **Decision Engine**: ALLOW (<70) / FLAG (70-99) / BLOCK (≥100)

**Performance**: Each step optimized for <100ms total latency

---

#### [NEW] [risk_scorer.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/risk_scorer.py)

**Features**:
- Aggregate scores from all triggered rules
- Weight adjustment based on rule combinations
- Decision thresholds: FLAG (≥70), BLOCK (≥100)
- Detailed reasoning for each triggered rule

---

### Testing & Validation

#### [NEW] [data_generator.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/tests/data_generator.py)

**Synthetic Data Generation**:
- **Legitimate Transactions** (80%): Normal patterns, daytime activity, typical amounts
- **Velocity Attacks** (8%): 5-10 rapid sends, night-time bursts
- **Mule Accounts** (7%): New accounts with pass-through behavior
- **Account Takeovers** (5%): New devices, location jumps, SIM swaps

**Volume**: 10,000 transactions with ground truth labels

**Cameroon-Specific Context**:
- Phone numbers: 237-6XX-XXXXXX (MTN), 237-6XX-XXXXXX (Orange)
- Typical amounts: 1,000 - 100,000 XAF
- Locations: Douala, Yaoundé, Bafoussam, Bamenda, Garoua
- Time zones: WAT (UTC+1)

---

#### [NEW] [test_data_structures.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/tests/test_data_structures.py)

**Unit Tests**:
- Bloom filter false positive rate validation
- Circular buffer overflow behavior
- Hash table collision handling
- Graph traversal correctness
- Trie pattern matching accuracy

---

#### [NEW] [test_detection.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/tests/test_detection.py)

**Integration Tests**:
- End-to-end transaction processing
- Multi-rule triggering scenarios
- Performance benchmarks (TPS and latency)
- Metric calculation: Precision, Recall, F1-Score, FPR

**Target Metrics**:
- Precision: >90% (minimize false positives)
- Recall: >85% (catch most fraud)
- F1-Score: >87%
- FPR: <5%

---

### Analytics & Reporting

#### [NEW] [performance_monitor.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/analytics/performance_monitor.py)

**Real-Time Metrics**:
- Transactions processed per second (TPS)
- Average/P95/P99 latency
- Queue depth and overflow events
- Memory usage per data structure

---

#### [NEW] [fraud_dashboard.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/src/analytics/fraud_dashboard.py)

**Visualizations**:
- Fraud detection rate over time
- Rule triggering frequency
- Risk score distribution
- Confusion matrix (TP, FP, TN, FN)

---

### Configuration & Entry Point

#### [NEW] [config.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/config.py)

**Configurable Parameters**:
- Bloom filter size and hash functions
- Circular buffer capacity per account
- Risk score thresholds (FLAG, BLOCK)
- Performance limits (max TPS, timeout)
- Cameroon-specific constants (currency, typical amounts, cities)

---

#### [NEW] [main.py](file:///c:/Users/ASUS/Documents/Fraud%20Detection/main.py)

**Entry Point**:
- Initialize all data structures
- Load blacklists and patterns
- Start detection pipeline
- Run synthetic workload
- Generate performance report

---

#### [NEW] [requirements.txt](file:///c:/Users/ASUS/Documents/Fraud%20Detection/requirements.txt)

**Dependencies**:
- `numpy`: Efficient array operations for bloom filter bit arrays
- `pandas`: Transaction data manipulation and analytics
- `networkx`: Graph algorithms (BFS, connected components)
- `mmh3`: MurmurHash3 for bloom filter hashing
- `pytest`: Testing framework

---

## Verification Plan

### Automated Tests

1. **Data Structure Validation**
   ```bash
   pytest tests/test_data_structures.py -v
   ```
   - Verify time complexity matches theoretical bounds
   - Measure memory usage against specifications
   - Test edge cases (overflow, empty states)

2. **Fraud Detection Accuracy**
   ```bash
   pytest tests/test_detection.py -v
   ```
   - Run 10,000 labeled transactions through pipeline
   - Calculate confusion matrix
   - Verify FPR <5%, Precision >90%

3. **Performance Benchmarks**
   ```bash
   python main.py --benchmark --transactions=10000
   ```
   - Measure TPS (target: ≥1,000)
   - Measure P99 latency (target: <100ms)
   - Profile bottlenecks with cProfile

### Manual Verification

1. **Code Review**: Verify data structure implementations match theoretical specifications from fraud scenarios document

2. **Fraud Scenario Walkthroughs**: Manually trace example fraud cases through pipeline to verify rule triggering logic

3. **Documentation**: Generate architecture diagrams showing data flow and component interactions
