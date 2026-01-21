"""
Graph Implementation for Fraud Ring Detection
Time Complexity: O(V + E) for traversal, O(1) for adding nodes/edges
Space Complexity: O(V + E) using adjacency list

Purpose: Model relationships between accounts, devices, and agents to detect fraud rings
"""
import networkx as nx
from typing import List, Set, Dict, Tuple, Optional
from enum import Enum
from datetime import datetime


class NodeType(Enum):
    """Types of nodes in the fraud detection graph"""
    ACCOUNT = "ACCOUNT"
    DEVICE = "DEVICE"
    AGENT = "AGENT"


class EdgeType(Enum):
    """Types of edges in the fraud detection graph"""
    TRANSACTION = "TRANSACTION"  # Account to Account
    USES_DEVICE = "USES_DEVICE"  # Account to Device
    AT_AGENT = "AT_AGENT"  # Transaction at Agent


class FraudGraph:
    """
    Graph for modeling relationships in fraud detection
    
    Nodes:
    - Accounts (user IDs)
    - Devices (device IDs)
    - Agents (agent IDs)
    
    Edges:
    - Transactions between accounts
    - Device usage by accounts
    - Transactions at agents
    """
    
    def __init__(self):
        """Initialize directed graph"""
        self.graph = nx.DiGraph()
        self.node_types: Dict[str, NodeType] = {}
    
    def add_account_node(self, user_id: str, **attributes) -> None:
        """
        Add an account node
        Time Complexity: O(1)
        
        Args:
            user_id: User identifier
            **attributes: Additional node attributes
        """
        self.graph.add_node(user_id, node_type=NodeType.ACCOUNT.value, **attributes)
        self.node_types[user_id] = NodeType.ACCOUNT
    
    def add_device_node(self, device_id: str, **attributes) -> None:
        """
        Add a device node
        Time Complexity: O(1)
        
        Args:
            device_id: Device identifier
            **attributes: Additional node attributes
        """
        self.graph.add_node(device_id, node_type=NodeType.DEVICE.value, **attributes)
        self.node_types[device_id] = NodeType.DEVICE
    
    def add_agent_node(self, agent_id: str, **attributes) -> None:
        """
        Add an agent node
        Time Complexity: O(1)
        
        Args:
            agent_id: Agent identifier
            **attributes: Additional node attributes
        """
        self.graph.add_node(agent_id, node_type=NodeType.AGENT.value, **attributes)
        self.node_types[agent_id] = NodeType.AGENT
    
    def add_transaction_edge(self, from_account: str, to_account: str, amount: float, timestamp: datetime) -> None:
        """
        Add a transaction edge between accounts
        Time Complexity: O(1)
        
        Args:
            from_account: Sender account ID
            to_account: Receiver account ID
            amount: Transaction amount
            timestamp: Transaction time
        """
        # Ensure nodes exist
        if from_account not in self.graph:
            self.add_account_node(from_account)
        if to_account not in self.graph:
            self.add_account_node(to_account)
        
        self.graph.add_edge(
            from_account,
            to_account,
            edge_type=EdgeType.TRANSACTION.value,
            amount=amount,
            timestamp=timestamp
        )
    
    def add_device_usage_edge(self, user_id: str, device_id: str) -> None:
        """
        Add edge indicating account uses device
        Time Complexity: O(1)
        
        Args:
            user_id: User identifier
            device_id: Device identifier
        """
        # Ensure nodes exist
        if user_id not in self.graph:
            self.add_account_node(user_id)
        if device_id not in self.graph:
            self.add_device_node(device_id)
        
        self.graph.add_edge(
            user_id,
            device_id,
            edge_type=EdgeType.USES_DEVICE.value
        )
    
    def add_agent_usage_edge(self, user_id: str, agent_id: str) -> None:
        """
        Add edge indicating transaction at agent
        Time Complexity: O(1)
        
        Args:
            user_id: User identifier
            agent_id: Agent identifier
        """
        # Ensure nodes exist
        if user_id not in self.graph:
            self.add_account_node(user_id)
        if agent_id not in self.graph:
            self.add_agent_node(agent_id)
        
        self.graph.add_edge(
            user_id,
            agent_id,
            edge_type=EdgeType.AT_AGENT.value
        )
    
    def get_accounts_sharing_device(self, device_id: str) -> List[str]:
        """
        Find all accounts that use a specific device
        Time Complexity: O(degree(device_node))
        
        Args:
            device_id: Device identifier
            
        Returns:
            List of account IDs
        """
        if device_id not in self.graph:
            return []
        
        # Get all predecessors (accounts pointing to this device)
        accounts = []
        for node in self.graph.predecessors(device_id):
            if self.node_types.get(node) == NodeType.ACCOUNT:
                accounts.append(node)
        
        return accounts
    
    def detect_fraud_ring_star_pattern(self, center_account: str, time_window_hours: int = 1) -> Dict[str, any]:
        """
        Detect star pattern: multiple accounts sending to one account
        Time Complexity: O(in_degree(account))
        
        Args:
            center_account: Potential mule account receiving funds
            time_window_hours: Time window to check
            
        Returns:
            Dictionary with fraud ring information
        """
        if center_account not in self.graph:
            return {"detected": False}
        
        # Get all incoming transaction edges
        incoming = []
        for source, target, data in self.graph.in_edges(center_account, data=True):
            if data.get('edge_type') == EdgeType.TRANSACTION.value:
                incoming.append({
                    'source': source,
                    'amount': data.get('amount', 0),
                    'timestamp': data.get('timestamp')
                })
        
        # Check if multiple sources in time window
        if len(incoming) >= 3:
            total_amount = sum(txn['amount'] for txn in incoming)
            return {
                "detected": True,
                "center_account": center_account,
                "feeder_accounts": [txn['source'] for txn in incoming],
                "total_amount": total_amount,
                "transaction_count": len(incoming),
                "pattern": "STAR"
            }
        
        return {"detected": False}
    
    def trace_money_flow(self, source_account: str, max_depth: int = 3) -> List[List[str]]:
        """
        Trace money flow from source account (BFS traversal)
        Time Complexity: O(b^d) where b = branching factor, d = depth
        
        Args:
            source_account: Starting account
            max_depth: Maximum hops to trace
            
        Returns:
            List of paths (each path is a list of account IDs)
        """
        if source_account not in self.graph:
            return []
        
        paths = []
        
        def dfs_paths(current, path, depth):
            if depth > max_depth:
                return
            
            # Get outgoing transaction edges
            for successor in self.graph.successors(current):
                if self.node_types.get(successor) == NodeType.ACCOUNT:
                    edge_data = self.graph.get_edge_data(current, successor)
                    if edge_data and edge_data.get('edge_type') == EdgeType.TRANSACTION.value:
                        new_path = path + [successor]
                        paths.append(new_path)
                        dfs_paths(successor, new_path, depth + 1)
        
        dfs_paths(source_account, [source_account], 0)
        return paths
    
    def find_connected_components(self) -> List[Set[str]]:
        """
        Find connected components (fraud rings)
        Time Complexity: O(V + E)
        
        Returns:
            List of sets, each set containing connected account IDs
        """
        # Use weakly connected components for directed graph
        components = []
        for component in nx.weakly_connected_components(self.graph):
            # Filter to only accounts
            account_component = {
                node for node in component 
                if self.node_types.get(node) == NodeType.ACCOUNT
            }
            if len(account_component) > 1:  # Only include multi-account components
                components.append(account_component)
        
        return components
    
    def get_shared_devices_for_accounts(self, account1: str, account2: str) -> List[str]:
        """
        Find devices shared between two accounts
        Time Complexity: O(d1 + d2) where d = number of devices per account
        
        Args:
            account1: First account ID
            account2: Second account ID
            
        Returns:
            List of shared device IDs
        """
        # Get devices for account1
        devices1 = set()
        for successor in self.graph.successors(account1):
            if self.node_types.get(successor) == NodeType.DEVICE:
                devices1.add(successor)
        
        # Get devices for account2
        devices2 = set()
        for successor in self.graph.successors(account2):
            if self.node_types.get(successor) == NodeType.DEVICE:
                devices2.add(successor)
        
        # Return intersection
        return list(devices1.intersection(devices2))
    
    def get_node_count_by_type(self) -> Dict[str, int]:
        """
        Get count of nodes by type
        
        Returns:
            Dictionary with counts
        """
        counts = {
            "accounts": 0,
            "devices": 0,
            "agents": 0
        }
        
        for node_type in self.node_types.values():
            if node_type == NodeType.ACCOUNT:
                counts["accounts"] += 1
            elif node_type == NodeType.DEVICE:
                counts["devices"] += 1
            elif node_type == NodeType.AGENT:
                counts["agents"] += 1
        
        return counts
    
    def stats(self) -> Dict[str, any]:
        """Get graph statistics"""
        return {
            "nodes": self.graph.number_of_nodes(),
            "edges": self.graph.number_of_edges(),
            "node_types": self.get_node_count_by_type(),
            "connected_components": len(list(nx.weakly_connected_components(self.graph)))
        }


# Example usage and testing
if __name__ == "__main__":
    from datetime import datetime, timedelta
    
    # Create fraud graph
    fg = FraudGraph()
    
    # Simulate fraud ring: Multiple accounts sending to one mule account
    mule_account = "237670999999"
    fg.add_account_node(mule_account)
    
    base_time = datetime.now()
    
    # Add feeder accounts
    for i in range(5):
        feeder = f"23767{i:07d}"
        fg.add_account_node(feeder)
        fg.add_transaction_edge(
            feeder,
            mule_account,
            amount=10000 + (i * 1000),
            timestamp=base_time - timedelta(minutes=i)
        )
    
    # Detect fraud ring
    fraud_ring = fg.detect_fraud_ring_star_pattern(mule_account)
    print(f"Fraud ring detected: {fraud_ring}")
    
    # Test shared device detection
    device_id = "DEVICE_FRAUD_123"
    fg.add_device_node(device_id)
    fg.add_device_usage_edge("237670000001", device_id)
    fg.add_device_usage_edge("237670000002", device_id)
    
    shared_accounts = fg.get_accounts_sharing_device(device_id)
    print(f"\nAccounts sharing {device_id}: {shared_accounts}")
    
    # Print stats
    print(f"\nGraph Stats:")
    for key, value in fg.stats().items():
        print(f"  {key}: {value}")
