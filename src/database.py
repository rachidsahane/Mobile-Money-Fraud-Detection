"""
Database Adapter
Handles persistence of account profiles and transaction history using SQLAlchemy
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent))

from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, Boolean, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import config
from typing import Optional, List

# Define Base
Base = declarative_base()

class DBAccountProfile(Base):
    """Account Profile Table"""
    __tablename__ = 'account_profiles'
    
    user_id = Column(String(50), primary_key=True)
    account_created = Column(DateTime)
    risk_score = Column(Integer, default=0)
    # Stored as comma-separated strings for simplicity in prototype
    typical_locations = Column(String(500), default="")
    device_history = Column(String(500), default="")
    
    average_daily_transactions = Column(Float, default=0.0)
    average_transaction_amount = Column(Float, default=0.0)
    total_transaction_volume_30d = Column(Float, default=0.0)
    last_transaction_time = Column(DateTime, nullable=True)
    
    is_agent = Column(Boolean, default=False)
    is_business = Column(Boolean, default=False)
    is_blacklisted = Column(Boolean, default=False)

class DBTransaction(Base):
    """Transaction History Table"""
    __tablename__ = 'transactions'
    
    txn_id = Column(String(50), primary_key=True)
    user_id = Column(String(50), nullable=False)
    amount = Column(Float, nullable=False)
    txn_type = Column(String(20), nullable=False)
    timestamp = Column(DateTime, nullable=False)
    recipient_id = Column(String(50), nullable=True)
    device_id = Column(String(50), nullable=True)
    location_city = Column(String(50), nullable=True)
    platform = Column(String(10), default="MTN")
    
    # Analysis results
    risk_score = Column(Integer, default=0)
    decision = Column(String(10), default="ALLOW")
    
    # Index for fast retrieval of user history
    __table_args__ = (
        Index('idx_user_time', 'user_id', 'timestamp'),
    )

class DatabaseAdapter:
    """
    Handles database operations
    """
    
    def __init__(self, connection_string: str = "postgresql://fraud_user:fraud_password@localhost:5432/fraud_detection"):
        self.engine = create_engine(connection_string)
        self.Session = sessionmaker(bind=self.engine)
        
    def init_db(self):
        """Create tables"""
        Base.metadata.create_all(self.engine)

    def reset_db(self):
        """Drop and recreate tables"""
        Base.metadata.drop_all(self.engine)
        Base.metadata.create_all(self.engine)
        
    def get_session(self):
        return self.Session()
    
    def get_profile(self, user_id: str) -> Optional[DBAccountProfile]:
        """Get profile from DB"""
        session = self.Session()
        try:
            return session.query(DBAccountProfile).filter_by(user_id=user_id).first()
        finally:
            session.close()
            
    def update_profile(self, profile_data: dict):
        """Update or create profile"""
        session = self.Session()
        try:
            profile = session.query(DBAccountProfile).filter_by(user_id=profile_data['user_id']).first()
            if not profile:
                profile = DBAccountProfile(**profile_data)
                session.add(profile)
            else:
                for key, value in profile_data.items():
                    setattr(profile, key, value)
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Error updating profile: {e}")
        finally:
            session.close()
            
    def add_transaction(self, txn_data: dict):
        """Add transaction record"""
        session = self.Session()
        try:
            txn = DBTransaction(**txn_data)
            session.merge(txn) # Use merge to avoid duplicates if ID exists
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"Error adding transaction: {e}")
        finally:
            session.close()

    def get_recent_transactions(self, user_id: str, limit: int = 50) -> List[DBTransaction]:
        """Get recent transactions for a user for history analysis"""
        session = self.Session()
        try:
            return session.query(DBTransaction)\
                .filter_by(user_id=user_id)\
                .order_by(DBTransaction.timestamp.desc())\
                .limit(limit)\
                .all()
        finally:
            session.close()
    def get_recent_alerts(self, limit: int = 20) -> List[DBTransaction]:
        """Get recent flagged/blocked transactions"""
        session = self.Session()
        try:
            return session.query(DBTransaction)\
                .filter(DBTransaction.decision.in_(['FLAG', 'BLOCK']))\
                .order_by(DBTransaction.timestamp.desc())\
                .limit(limit)\
                .all()
        finally:
            session.close()

    def get_stats(self) -> dict:
        """Get dashboard statistics from DB"""
        session = self.Session()
        try:
            total = session.query(DBTransaction).count()
            blocked = session.query(DBTransaction).filter_by(decision='BLOCK').count()
            flagged = session.query(DBTransaction).filter_by(decision='FLAG').count()
            profiles = session.query(DBAccountProfile).count()
            
            return {
                "transactions_processed": total,
                "blocked": blocked,
                "flagged": flagged,
                "account_profiles": profiles
            }
        except Exception:
            return {
                "transactions_processed": 0,
                "blocked": 0,
                "flagged": 0,
                "account_profiles": 0
            }
        finally:
            session.close()
