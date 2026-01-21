"""
Risk Scoring System
Aggregates rule scores and determines final decision
"""
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent))

from models import Transaction, RiskAssessment, RuleResult, Decision
from typing import List, Dict, Any
import config


class RiskScorer:
    """
    Risk scoring and decision engine
    
    Aggregates scores from all triggered rules and determines action
    """
    
    def __init__(
        self,
        flag_threshold: int = config.RISK_THRESHOLD_FLAG,
        block_threshold: int = config.RISK_THRESHOLD_BLOCK
    ):
        """
        Initialize risk scorer
        
        Args:
            flag_threshold: Score threshold to flag for review
            block_threshold: Score threshold to block immediately
        """
        self.flag_threshold = flag_threshold
        self.block_threshold = block_threshold
    
    def calculate_risk_score(self, rule_results: List[RuleResult]) -> RiskAssessment:
        """
        Calculate total risk score from triggered rules
        
        Args:
            rule_results: List of triggered rule results
            
        Returns:
            RiskAssessment with total score and decision
        """
        # Filter for triggered rules only
        triggered_rules = [r for r in rule_results if r.triggered]
        
        # Calculate total score
        total_score = sum(r.score for r in triggered_rules)
        
        # Create risk assessment
        assessment = RiskAssessment(
            txn_id="",  # Will be set by caller
            total_risk_score=total_score,
            rules_triggered=triggered_rules
        )
        
        # Determine decision
        assessment.finalize_decision(self.flag_threshold, self.block_threshold)
        
        return assessment
    
    def apply_rule_combinations(self, rule_results: List[RuleResult]) -> List[RuleResult]:
        """
        Apply additional scoring for specific rule combinations
        
        Certain combinations indicate higher risk:
        - Velocity + Takeover = Likely compromised account
        - Mule + Velocity = Active money laundering
        
        Args:
            rule_results: List of rule results
            
        Returns:
            Updated rule results with combination bonuses
        """
        triggered_rules = {r.rule_id: r for r in rule_results if r.triggered}
        
        # Velocity + Takeover combination
        has_velocity = any(r.startswith('V') for r in triggered_rules.keys())
        has_takeover = any(r.startswith('T') for r in triggered_rules.keys())
        
        if has_velocity and has_takeover:
            # Add combination bonus
            combination_rule = RuleResult(
                "COMBO_VT",
                20,
                "Velocity attack + Account takeover = Compromised account actively draining funds"
            )
            rule_results.append(combination_rule)
        
        # Mule + Velocity combination
        has_mule = any(r.startswith('M') for r in triggered_rules.keys())
        
        if has_mule and has_velocity:
            combination_rule = RuleResult(
                "COMBO_MV",
                15,
                "Mule behavior + Velocity = Active money laundering"
            )
            rule_results.append(combination_rule)
        
        return rule_results
    
    def get_decision_action(self, decision: Decision) -> Dict[str, Any]:
        """
        Get recommended action for decision
        
        Args:
            decision: Decision enum
            
        Returns:
            Dictionary with action details
        """
        if decision == Decision.BLOCK:
            return {
                "action": "BLOCK",
                "description": "Block transaction immediately",
                "alert_level": "CRITICAL",
                "notify_user": True,
                "notify_admin": True,
                "freeze_account": False  # Optional additional action
            }
        elif decision == Decision.FLAG:
            return {
                "action": "FLAG",
                "description": "Flag for manual review",
                "alert_level": "WARNING",
                "notify_user": True,
                "notify_admin": True,
                "freeze_account": False
            }
        else:  # ALLOW
            return {
                "action": "ALLOW",
                "description": "Allow transaction to proceed",
                "alert_level": "INFO",
                "notify_user": False,
                "notify_admin": False,
                "freeze_account": False
            }
    
    def generate_score_breakdown(self, assessment: RiskAssessment) -> str:
        """
        Generate human-readable score breakdown
        
        Args:
            assessment: Risk assessment
            
        Returns:
            Formatted string with score breakdown
        """
        lines = []
        lines.append(f"Risk Assessment Breakdown")
        lines.append(f"=" * 50)
        lines.append(f"Total Risk Score: {assessment.total_risk_score}")
        lines.append(f"Decision: {assessment.decision.value}")
        lines.append(f"")
        
        if assessment.rules_triggered:
            lines.append(f"Triggered Rules:")
            for rule in assessment.rules_triggered:
                lines.append(f"  [{rule.rule_id}] +{rule.score:3d} - {rule.reason}")
        else:
            lines.append("No rules triggered")
        
        lines.append(f"")
        
        # Decision thresholds
        lines.append(f"Thresholds:")
        lines.append(f"  ALLOW:  < {self.flag_threshold}")
        lines.append(f"  FLAG:   {self.flag_threshold} - {self.block_threshold-1}")
        lines.append(f"  BLOCK:  >= {self.block_threshold}")
        
        return "\n".join(lines)


# Example usage and testing
if __name__ == "__main__":
    from models import RuleResult
    
    # Create risk scorer
    scorer = RiskScorer()
    
    # Simulate triggered rules
    print("Test Case 1: Moderate Risk (Should FLAG)")
    print("-" * 50)
    rules = [
        RuleResult("V1", 40, "5 transactions in 5 minutes"),
        RuleResult("V2", 35, "High amount velocity")
    ]
    
    assessment = scorer.calculate_risk_score(rules)
    print(scorer.generate_score_breakdown(assessment))
    print(f"\nAction: {scorer.get_decision_action(assessment.decision)}")
    
    print("\n\n")
    
    # High risk case
    print("Test Case 2: High Risk (Should BLOCK)")
    print("-" * 50)
    rules = [
        RuleResult("T2", 70, "Geographic impossibility"),
        RuleResult("T1", 65, "New device + high value"),
        RuleResult("V1", 40, "Velocity attack")
    ]
    
    # Apply combinations
    rules = scorer.apply_rule_combinations(rules)
    
    assessment = scorer.calculate_risk_score(rules)
    print(scorer.generate_score_breakdown(assessment))
    print(f"\nAction: {scorer.get_decision_action(assessment.decision)}")
