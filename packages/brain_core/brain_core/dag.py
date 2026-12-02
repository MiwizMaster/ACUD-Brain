"""DAG phụ thuộc: phát hiện chu trình, thứ tự topo, lan truyền STALE."""
from __future__ import annotations

from collections import defaultdict, deque
from typing import Hashable, Iterable


class CycleError(ValueError):
    def __init__(self, cycle: list):
        super().__init__("Phát hiện chu trình phụ thuộc: " + " -> ".join(map(str, cycle)))
        self.cycle = cycle


def find_cycle(edges: Iterable[tuple[Hashable, Hashable]]) -> list | None:
    """edges: (a, b) nghĩa là a phụ thuộc b (b phải xong trước a)."""
    graph: dict = defaultdict(list)
    nodes = set()
    for a, b in edges:
        graph[a].append(b)
        nodes.update((a, b))
    WHITE, GREY, BLACK = 0, 1, 2
    color = {n: WHITE for n in nodes}
    parent: dict = {}
    for start in nodes:
        if color[start] != WHITE:
            continue
        stack = [(start, iter(graph[start]))]
        color[start] = GREY
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                color[node] = BLACK
                stack.pop()
                continue
            if color[nxt] == GREY:
                cycle = [nxt]
                cur = node
                while cur != nxt:
                    cycle.append(cur)
                    cur = parent[cur]
                cycle.append(nxt)
                return list(reversed(cycle))
            if color[nxt] == WHITE:
                parent[nxt] = node
                color[nxt] = GREY
                stack.append((nxt, iter(graph[nxt])))
    return None


def assert_acyclic(edges: Iterable[tuple[Hashable, Hashable]]) -> None:
    edges = list(edges)
    cycle = find_cycle(edges)
    if cycle:
        raise CycleError(cycle)


def topo_order(nodes: Iterable[Hashable], edges: Iterable[tuple[Hashable, Hashable]]) -> list:
    nodes = list(nodes)
    edges = list(edges)
    assert_acyclic(edges)
    indeg = {n: 0 for n in nodes}
    rev: dict = defaultdict(list)
    for a, b in edges:
        indeg[a] = indeg.get(a, 0) + 1
        indeg.setdefault(b, 0)
        rev[b].append(a)
    q = deque(sorted((n for n, d in indeg.items() if d == 0), key=str))
    out = []
    while q:
        n = q.popleft()
        out.append(n)
        for m in rev[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                q.append(m)
    return out


def downstream(start: Iterable[Hashable], edges: Iterable[tuple[Hashable, Hashable]]) -> set:
    """Tất cả nút phụ thuộc (trực tiếp/gián tiếp) vào các nút start."""
    rev: dict = defaultdict(list)
    for a, b in edges:
        rev[b].append(a)
    seen: set = set()
    q = deque(start)
    while q:
        n = q.popleft()
        for m in rev[n]:
            if m not in seen:
                seen.add(m)
                q.append(m)
    return seen
