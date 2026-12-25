from structures import Queue


class Graph:
    """Simple undirected graph backed by an adjacency list dict of sets."""

    def __init__(self):
        self.adj = {}

    def add_node(self, node):
        if node not in self.adj:
            self.adj[node] = set()

    def add_edge(self, node_a, node_b):
        self.add_node(node_a)
        self.add_node(node_b)
        if node_a == node_b:
            return
        self.adj[node_a].add(node_b)
        self.adj[node_b].add(node_a)

    def has_edge(self, node_a, node_b):
        if node_a not in self.adj:
            return False
        return node_b in self.adj[node_a]

    def bfs(self, start):
        if start not in self.adj:
            return []
        visited = set([start])
        order = []
        queue = Queue()
        queue.enqueue(start)
        while not queue.is_empty():
            current = queue.dequeue()
            order.append(current)
            for neighbor in sorted(self.adj[current]):
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.enqueue(neighbor)
        return order

    def connected_components(self):
        visited = set()
        components = []
        for node in sorted(self.adj.keys()):
            if node in visited:
                continue
            component = self.bfs(node)
            for member in component:
                visited.add(member)
            components.append(component)
        return components

    def edges(self):
        edge_list = []
        seen = set()
        for node_a in sorted(self.adj.keys()):
            for node_b in sorted(self.adj[node_a]):
                edge_key = (node_a, node_b) if node_a < node_b else (node_b, node_a)
                if edge_key not in seen:
                    seen.add(edge_key)
                    edge_list.append(edge_key)
        return edge_list
