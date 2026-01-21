# 🛡️ Mobile Money Fraud Detection System (Cameroon)

A robust, "dual-interface" fraud detection system designed for MTN & Orange Money transactions in Cameroon. This system uses advanced data structures, graph analysis, and behavioral profiling to detect fraud in real-time.

## 🚀 Key Features

*   **Dual Interface**:
    *   **CLI Mode**: High-performance batch processing of transaction files.
    *   **Web Dashboard**: Real-time visualization of alerts, metrics, and traffic.
*   **Database Persistence**: Uses **PostgreSQL** to store user profiles, history, and fraud alerts.
*   **Advanced Detection**:
    *   Bloom Filters for blacklist lookups.
    *   Graph Analysis for money laundering rings.
    *   Velocity Checks (Circular Buffers).
    *   Cameroon-specific rules (City distances, prefixes).
*   **Real-Time Simulation**: Includes a traffic generator to mimic live mobile money streams.

---

## 🛠️ Installation & Setup

### 1. Prerequisites
*   Python 3.8+
*   Docker & Docker Compose (for the database)

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Start Database
Start the PostgreSQL container:
```bash
docker-compose up -d
```
*The system will automatically initialize tables on first run.*

---

## 🏃 Usage Guide

### 1. Run Unit Tests (Verification)
Ensure all logic (Rules, Database, Data Structures) is working correctly.
```bash
python tests/test_suite.py
```
*Expected Result: "OK" (All tests pass).*

### 2. Generate Test Data
Create a synthetic dataset (`transactions.json`) with realistic fraud patterns (Velocity attacks, Mule accounts).
```bash
python generate_data.py
```

### 3. Run Main Logic (CLI Mode)
Analyze the generated JSON file in batch mode.
```bash
python main.py --mode json_file --file transactions.json
```
*Displays a performance summary and fraud statistics.*

### 4. Run Web Dashboard (Live Demo)
Launch the real-time web interface with **automatic background traffic**.
```bash
python main.py --mode server --simulate --reset
```
* Open your browser to: **[http://localhost:5000/dashboard](http://localhost:5000/dashboard)**
* You will see transactions appearing and updating in real-time!

### 5. Simulate Live Traffic (Alternative)
If you prefer running the simulation manually:
```bash
python main.py --mode server --reset
```
Then, in a new terminal:
```bash
python simulate_live_traffic.py
```
*This sends a stream of transactions to the server. Watch the Dashboard update in real-time!*

---

## 📂 Project Structure

```
├── main.py                 # Entry point (CLI & Server)
├── generate_data.py        # Synthetic data generator
├── simulate_live_traffic.py# Live traffic simulator
├── transactions.json       # Generated dataset
├── requirements.txt        # Python dependencies
├── docker-compose.yml      # DB configuration
├── tests/
│   └── test_suite.py       # Comprehensive unit tests
└── src/
    ├── app.py              # Flask Web App & API
    ├── database.py         # SQLAlchemy DB Adapter
    ├── detection_pipeline.py # Core Orchestrator
    ├── ingestion.py        # Data Normalization (MTN/Orange)
    ├── models.py           # Data Classes (Transaction, Profile)
    ├── rules/              # Fraud Logic (Velocity, Mule, Takeover)
    ├── data_structures/    # Custom Structures (Bloom, Graph, Trie)
    └── templates/          # HTML Dashboard
```

## 📊 Performance
The system targets <100ms latency per transaction.
*   **Throughput**: ~80-100 TPS (Transactions Per Second).
*   **Latency**: ~10-15ms average.
