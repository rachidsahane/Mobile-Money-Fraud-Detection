"""
JSON Loader
Simulates external system by reading transaction batches from JSON files
"""
import json
import time
from typing import Generator, List, Dict, Any
from pathlib import Path
from datetime import datetime

class JsonDataLoader:
    """
    Loads transactions from JSON file and streams them
    """
    
    def __init__(self, file_path: str):
        self.file_path = file_path
        
    def load_and_sort(self) -> List[Dict[str, Any]]:
        """
        Load all transactions and sort by timestamp
        """
        try:
            with open(self.file_path, 'r') as f:
                data = json.load(f)
                
            # Ensure it's a list
            if isinstance(data, dict):
                # Handle case where it might be wrapped like {"transactions": [...]}
                if "transactions" in data:
                    data = data["transactions"]
                else:
                    data = [data]
            
            # Sort by timestamp
            # Handles different timestamp formats if necessary, assuming ISO format string or similar
            def parse_time(txn):
                ts = txn.get('timestamp')
                try:
                    return datetime.fromisoformat(ts.replace('Z', '+00:00'))
                except:
                    return datetime.min

            data.sort(key=parse_time)
            return data
            
        except FileNotFoundError:
            print(f"File not found: {self.file_path}")
            return []
        except json.JSONDecodeError:
            print(f"Invalid JSON file: {self.file_path}")
            return []

    def stream_transactions(self, delay_ms: int = 0) -> Generator[Dict[str, Any], None, None]:
        """
        Yields transactions one by one, optionally with delay
        """
        sorted_data = self.load_and_sort()
        
        for txn in sorted_data:
            if delay_ms > 0:
                time.sleep(delay_ms / 1000.0)
            yield txn
