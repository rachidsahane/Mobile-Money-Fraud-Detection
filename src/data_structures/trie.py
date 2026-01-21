"""
Trie (Prefix Tree) Implementation for Pattern Matching
Time Complexity: O(L) for insert and search, where L = pattern length
Space Complexity: O(ALPHABET_SIZE × N × L) with prefix sharing

Purpose: Fast pattern matching for suspicious USSD codes and transaction sequences
"""
from typing import Dict, List, Optional, Any


class TrieNode:
    """Node in the Trie"""
    
    def __init__(self):
        """Initialize trie node"""
        self.children: Dict[str, 'TrieNode'] = {}
        self.is_end_of_pattern = False
        self.pattern_data: Optional[Dict[str, Any]] = None  # Store metadata


class Trie:
    """
    Trie for pattern matching
    
    Use cases:
    - Suspicious USSD code detection
    - Transaction sequence patterns
    - Fake agent code patterns
    """
    
    def __init__(self):
        """Initialize trie with root node"""
        self.root = TrieNode()
        self.pattern_count = 0
    
    def insert(self, pattern: str, pattern_data: Optional[Dict[str, Any]] = None) -> None:
        """
        Insert a pattern into the trie
        Time Complexity: O(L) where L = pattern length
        
        Args:
            pattern: Pattern string to insert
            pattern_data: Optional metadata about the pattern
        """
        node = self.root
        
        for char in pattern:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
        
        node.is_end_of_pattern = True
        node.pattern_data = pattern_data or {}
        self.pattern_count += 1
    
    def search(self, pattern: str) -> bool:
        """
        Search for exact pattern match
        Time Complexity: O(L) where L = pattern length
        
        Args:
            pattern: Pattern to search
            
        Returns:
            True if pattern exists in trie
        """
        node = self.root
        
        for char in pattern:
            if char not in node.children:
                return False
            node = node.children[char]
        
        return node.is_end_of_pattern
    
    def starts_with(self, prefix: str) -> bool:
        """
        Check if any pattern starts with the given prefix
        Time Complexity: O(L) where L = prefix length
        
        Args:
            prefix: Prefix to check
            
        Returns:
            True if prefix exists
        """
        node = self.root
        
        for char in prefix:
            if char not in node.children:
                return False
            node = node.children[char]
        
        return True
    
    def get_pattern_data(self, pattern: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a pattern
        Time Complexity: O(L)
        
        Args:
            pattern: Pattern to lookup
            
        Returns:
            Pattern metadata if exists, None otherwise
        """
        node = self.root
        
        for char in pattern:
            if char not in node.children:
                return None
            node = node.children[char]
        
        return node.pattern_data if node.is_end_of_pattern else None
    
    def find_all_with_prefix(self, prefix: str) -> List[str]:
        """
        Find all patterns that start with given prefix
        Time Complexity: O(P) where P = number of patterns with prefix
        
        Args:
            prefix: Prefix to match
            
        Returns:
            List of matching patterns
        """
        node = self.root
        
        # Navigate to prefix end
        for char in prefix:
            if char not in node.children:
                return []
            node = node.children[char]
        
        # Collect all patterns from this node
        patterns = []
        self._collect_patterns(node, prefix, patterns)
        return patterns
    
    def _collect_patterns(self, node: TrieNode, current_pattern: str, patterns: List[str]) -> None:
        """
        Recursively collect all patterns from a node
        
        Args:
            node: Current trie node
            current_pattern: Pattern built so far
            patterns: List to collect patterns
        """
        if node.is_end_of_pattern:
            patterns.append(current_pattern)
        
        for char, child_node in node.children.items():
            self._collect_patterns(child_node, current_pattern + char, patterns)
    
    def __len__(self) -> int:
        """Return number of patterns in trie"""
        return self.pattern_count
    
    def __contains__(self, pattern: str) -> bool:
        """Support 'in' operator"""
        return self.search(pattern)


class USSDCodeTrie(Trie):
    """
    Specialized Trie for USSD code detection
    
    Stores known fraudulent USSD codes like:
    - *170*1*3*9# (fake MTN code)
    - *133*5*2*7# (fake Orange code)
    """
    
    def add_fraudulent_code(self, ussd_code: str, description: str, risk_score: int) -> None:
        """
        Add a fraudulent USSD code
        
        Args:
            ussd_code: USSD code pattern
            description: Description of fraud
            risk_score: Risk score to assign
        """
        pattern_data = {
            "description": description,
            "risk_score": risk_score,
            "type": "USSD_FRAUD"
        }
        self.insert(ussd_code, pattern_data)
    
    def check_ussd_code(self, ussd_code: str) -> Dict[str, Any]:
        """
        Check if USSD code is fraudulent
        
        Args:
            ussd_code: USSD code to check
            
        Returns:
            Dictionary with fraud information
        """
        if self.search(ussd_code):
            data = self.get_pattern_data(ussd_code)
            return {
                "is_fraudulent": True,
                "description": data.get("description", ""),
                "risk_score": data.get("risk_score", 0)
            }
        
        return {"is_fraudulent": False}


class TransactionSequenceTrie(Trie):
    """
    Specialized Trie for transaction sequence patterns
    
    Encodes sequences like:
    - SSSSS = 5 consecutive sends (velocity attack)
    - RSRS = Receive-Send pattern (mule behavior)
    - CWCW = Cash-in, Withdraw pattern (structuring)
    """
    
    def add_suspicious_sequence(self, sequence: str, description: str, risk_score: int) -> None:
        """
        Add a suspicious transaction sequence
        
        Args:
            sequence: Encoded sequence (e.g., "SSSSS")
            description: Description of pattern
            risk_score: Risk score to assign
        """
        pattern_data = {
            "description": description,
            "risk_score": risk_score,
            "type": "SEQUENCE_PATTERN"
        }
        self.insert(sequence, pattern_data)
    
    def encode_transaction_sequence(self, transactions: List[str]) -> str:
        """
        Encode list of transaction types to sequence string
        
        Args:
            transactions: List of transaction types
            
        Returns:
            Encoded sequence string
        """
        encoding = {
            "SEND": "S",
            "RECEIVE": "R",
            "CASH_IN": "I",
            "CASH_OUT": "W",
            "BILL_PAYMENT": "B"
        }
        
        return "".join(encoding.get(txn, "X") for txn in transactions)
    
    def check_sequence(self, transactions: List[str]) -> Dict[str, Any]:
        """
        Check if transaction sequence matches suspicious pattern
        
        Args:
            transactions: List of transaction types
            
        Returns:
            Dictionary with pattern information
        """
        sequence = self.encode_transaction_sequence(transactions)
        
        if self.search(sequence):
            data = self.get_pattern_data(sequence)
            return {
                "pattern_detected": True,
                "sequence": sequence,
                "description": data.get("description", ""),
                "risk_score": data.get("risk_score", 0)
            }
        
        return {"pattern_detected": False}


class AgentCodeTrie(Trie):
    """
    Specialized Trie for fake agent code detection
    
    Detects patterns like:
    - AGENT_99999 (sequential)
    - AGENT_00000 (placeholder)
    - AGENT_TEST123 (testing codes)
    """
    
    def add_fake_agent_pattern(self, pattern: str, description: str) -> None:
        """
        Add a fake agent code pattern
        
        Args:
            pattern: Agent code pattern
            description: Description of why it's fake
        """
        pattern_data = {
            "description": description,
            "type": "FAKE_AGENT"
        }
        self.insert(pattern, pattern_data)
    
    def check_agent_code(self, agent_code: str) -> Dict[str, Any]:
        """
        Check if agent code matches fake pattern
        
        Args:
            agent_code: Agent code to check
            
        Returns:
            Dictionary with check results
        """
        # Check exact match
        if self.search(agent_code):
            data = self.get_pattern_data(agent_code)
            return {
                "is_fake": True,
                "description": data.get("description", "")
            }
        
        # Check prefix matches (e.g., "AGENT_TEST" matches "AGENT_TEST123")
        for prefix_len in range(len(agent_code), 0, -1):
            prefix = agent_code[:prefix_len]
            if self.search(prefix):
                data = self.get_pattern_data(prefix)
                return {
                    "is_fake": True,
                    "description": data.get("description", ""),
                    "matched_prefix": prefix
                }
        
        return {"is_fake": False}


# Example usage and testing
if __name__ == "__main__":
    # Test USSD Code Trie
    print("Testing USSD Code Trie:")
    ussd_trie = USSDCodeTrie()
    
    ussd_trie.add_fraudulent_code("*170*1*3*9#", "Fake MTN transfer code", 80)
    ussd_trie.add_fraudulent_code("*133*5*2*7#", "Fake Orange code", 80)
    ussd_trie.add_fraudulent_code("*888#", "Known scam code", 90)
    
    # Test legitimate and fraudulent codes
    test_codes = ["*170*1*3*9#", "*126#", "*888#"]
    for code in test_codes:
        result = ussd_trie.check_ussd_code(code)
        print(f"  {code}: {result}")
    
    # Test Transaction Sequence Trie
    print("\nTesting Transaction Sequence Trie:")
    seq_trie = TransactionSequenceTrie()
    
    seq_trie.add_suspicious_sequence("SSSSS", "Rapid consecutive sends (velocity attack)", 40)
    seq_trie.add_suspicious_sequence("RSRS", "Receive-Send pattern (mule behavior)", 50)
    seq_trie.add_suspicious_sequence("IWCW", "Cash-in Withdraw pattern (structuring)", 35)
    
    # Test sequences
    test_sequences = [
        ["SEND", "SEND", "SEND", "SEND", "SEND"],
        ["RECEIVE", "SEND", "RECEIVE", "SEND"],
        ["CASH_IN", "RECEIVE"]
    ]
    
    for seq in test_sequences:
        result = seq_trie.check_sequence(seq)
        print(f"  {seq}: {result}")
    
    # Test Agent Code Trie
    print("\nTesting Agent Code Trie:")
    agent_trie = AgentCodeTrie()
    
    agent_trie.add_fake_agent_pattern("AGENT_99999", "Sequential test code")
    agent_trie.add_fake_agent_pattern("AGENT_00000", "Placeholder code")
    agent_trie.add_fake_agent_pattern("AGENT_TEST", "Testing prefix")
    
    # Test agent codes
    test_agents = ["AGENT_99999", "AGENT_12345", "AGENT_TEST123"]
    for agent in test_agents:
        result = agent_trie.check_agent_code(agent)
        print(f"  {agent}: {result}")
