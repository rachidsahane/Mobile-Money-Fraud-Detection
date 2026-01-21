"""
Web Interface & API
Flask application for real-time fraud detection API and dashboard
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from flask import Flask, request, jsonify, render_template, redirect
from detection_pipeline import FraudDetectionEngine
from src.ingestion import TransactionIngestion
from src.database import DatabaseAdapter
from src.models import Transaction
import config
from datetime import datetime

app = Flask(__name__)

# Global instances
engine = None
db = None

def get_engine():
    global engine, db
    if engine is None:
        # Initialize DB
        try:
            db = DatabaseAdapter()
            db.init_db()
            print("Connected to Database")
        except Exception as e:
            print(f"DB Connection failed: {e}")
            db = None
        
        engine = FraudDetectionEngine(db_adapter=db)
    return engine

@app.route('/')
def home():
    return redirect('/dashboard')

@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({"status": "healthy", "timestamp": datetime.now()})

@app.route('/api/analyze', methods=['POST'])
def analyze_transaction():
    """
    API Endpoint for mobile money system to send transaction data
    """
    try:
        raw_data = request.json
        
        # Ingest and normalize
        # Determine platform based on payload or header (defaulting to generic for now)
        platform = raw_data.get('platform', 'MTN') 
        txn = TransactionIngestion.normalize_transaction(raw_data, platform)
        
        if not txn:
            return jsonify({
                "status": "error",
                "message": "Invalid transaction format"
            }), 400
            
        # Validate
        is_valid, msg = TransactionIngestion.validate_transaction(txn)
        if not is_valid:
             return jsonify({
                "status": "error",
                "message": f"Validation failed: {msg}"
            }), 400
            
        # Analyze
        detection_engine = get_engine()
        assessment = detection_engine.process_transaction(txn)
        
        # Construct response
        response = {
            "transaction_id": txn.txn_id,
            "status": "processed",
            "decision": assessment.decision.value,
            "risk_score": assessment.total_risk_score,
            "processing_time_ms": assessment.processing_time_ms,
            "triggered_rules": [r.rule_id for r in assessment.rules_triggered]
        }
        
        # Message to Mobile Money System
        if assessment.decision.value == "BLOCK":
            response["message"] = "Transaction rejected due to high fraud risk."
            return jsonify(response), 403 # Forbidden
        elif assessment.decision.value == "FLAG":
             response["message"] = "Transaction flagged for review."
             return jsonify(response), 200
        else:
             response["message"] = "Transaction authorized."
             return jsonify(response), 200

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@app.route('/dashboard', methods=['GET'])
def dashboard():
    """
    Simple HTML dashboard
    """
    engine = get_engine()
    
    # Get stats
    stats = {}
    alerts = []
    
    if db:
        stats = db.get_stats()
        alerts = db.get_recent_alerts(limit=50)
        # Add latency from engine if available (since DB doesn't track live latency average easily without complex query)
        mem_stats = engine.get_statistics()
        stats['avg_latency_ms'] = mem_stats.get('avg_latency_ms', 0)
        stats['graph_stats'] = mem_stats.get('graph_stats', {'nodes': 0})
    else:
        stats = engine.get_statistics()
        stats['transactions_processed'] = stats.get('transactions_processed', 0)
        stats['blocked'] = stats.get('blocked', 0)
        stats['flagged'] = stats.get('flagged', 0)
    
    return render_template('dashboard.html', stats=stats, alerts=alerts)

@app.route('/api/stats', methods=['GET'])
def get_stats_api():
    """
    API endpoint for real-time dashboard updates
    """
    engine = get_engine()
    stats = {}
    alerts = []
    
    if db:
        stats = db.get_stats()
        # Serialize alerts manually since they are SQLAlchemy objects
        raw_alerts = db.get_recent_alerts(limit=50)
        alerts = [{
            "txn_id": t.txn_id,
            "user_id": t.user_id,
            "amount": t.amount,
            "risk_score": t.risk_score,
            "decision": t.decision,
            "timestamp": t.timestamp.isoformat()
        } for t in raw_alerts]
        
        mem_stats = engine.get_statistics()
        stats['avg_latency_ms'] = mem_stats.get('avg_latency_ms', 0)
    else:
        stats = engine.get_statistics()
        # Fallback empty alerts if no DB
    
    return jsonify({
        "stats": stats,
        "alerts": alerts
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
