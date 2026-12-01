"""Graph solver. Works ONLY on a graph, never on pixels or on any model output."""
from __future__ import annotations

from collections import Counter, deque

from .layout import Layout


class Plan:
    """rooms + adjacency (doorways) + number of exits per room."""

    def __init__(self, adj: dict[str, set[str]], exits: Counter):
        self.adj = adj
        self.exits = exits

    @staticmethod
    def from_layout(layout: Layout) -> "Plan":
        lab = lambda rc: layout.labels[rc[0]][rc[1]]
        adj = {lab((r, c)): set() for r in range(layout.rows) for c in range(layout.cols)}
        for a, b in layout.doors:
            adj[lab(a)].add(lab(b))
            adj[lab(b)].add(lab(a))
        ex = Counter(lab((r, c)) for r, c, _ in layout.exits)
        return Plan(adj, ex)

    # -- answers ------------------------------------------------------------------
    def n_exits(self) -> int:
        return sum(self.exits.values())

    def n_doorways(self, room: str) -> int:
        return len(self.adj[room]) + self.exits[room]

    def hops_to_outside(self, room: str) -> int:
        """Doorways passed to leave the building, counting the final exit door."""
        dist = {room: 0}
        q = deque([room])
        while q:
            u = q.popleft()
            if self.exits[u] > 0:
                return dist[u] + 1
            for v in self.adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return -1

    def distance(self, a: str, b: str, forbidden: str | None = None) -> int:
        """Doorways between two rooms (-1 if unreachable). Leaving the building is not allowed."""
        if a == forbidden or b == forbidden:
            return -1
        dist = {a: 0}
        q = deque([a])
        while q:
            u = q.popleft()
            if u == b:
                return dist[u]
            for v in self.adj[u]:
                if v != forbidden and v not in dist:
                    dist[v] = dist[u] + 1
                    q.append(v)
        return -1

    def can_reach_avoiding(self, a: str, b: str, avoid: str) -> bool:
        return self.distance(a, b, forbidden=avoid) >= 0
