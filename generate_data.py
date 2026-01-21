"""
Generate JSON Test Data
Script to generate synthetic transactions and save to JSON
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from tests.data_generator import DataGenerator

def main():
    print("Generating synthetic data...")
    generator = DataGenerator(seed=42)
    
    # Generate 1000 transactions
    transactions = generator.generate_mixed_dataset(
        total_transactions=1000,
        fraud_ratio={
            "legitimate": 80,
            "velocity": 8,
            "mule": 7,
            "takeover": 5
        }
    )
    
    output_file = "transactions.json"
    generator.save_to_json(transactions, output_file)
    print("Done!")

if __name__ == "__main__":
    main()
