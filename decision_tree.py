"""The story as a decision tree.

Every node of the tree is a *situation* (room + what the player owns and knows).
Every edge is a choice the player can make.  Starting from any situation the
tree is expanded to a chosen depth, so you can see how each choice leads to a
different branch with different clues, different dangers and different endings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .models import Action
from .rules import apply_action, is_available, is_ended


@dataclass
class TreeNode:
    node_id: int
    depth: int
    room: str
    facts: frozenset
    parent: Optional[int] = None
    action: Optional[Action] = None          # the choice that led to this node
    children: List[int] = field(default_factory=list)

    @property
    def is_ending(self) -> bool:
        return is_ended(self.facts)


class DecisionTree:
    """Breadth-limited expansion of the choices available from a situation."""

    def __init__(self, world, room: str, facts: frozenset, max_depth: int = 2,
                 max_nodes: int = 600):
        self.world = world
        self.max_depth = max_depth
        self.nodes: Dict[int, TreeNode] = {0: TreeNode(0, 0, room, frozenset(facts))}
        self._build(max_nodes)

    def _build(self, max_nodes: int) -> None:
        frontier = [0]
        next_id = 1
        while frontier:
            node = self.nodes[frontier.pop(0)]
            if node.depth >= self.max_depth or node.is_ending:
                continue
            for action in self.world.actions_by_room.get(node.room, []):
                if not is_available(action, node.facts):
                    continue
                if next_id >= max_nodes:
                    return
                room, facts = apply_action(node.room, node.facts, action)
                child = TreeNode(next_id, node.depth + 1, room, facts, node.node_id, action)
                self.nodes[next_id] = child
                node.children.append(next_id)
                frontier.append(next_id)
                next_id += 1

    # ------------------------------------------------------------------
    def root(self) -> TreeNode:
        return self.nodes[0]

    def leaves(self) -> List[TreeNode]:
        return [n for n in self.nodes.values() if not n.children]

    def branching_by_depth(self) -> Dict[int, float]:
        """Average number of choices (children) per node at every depth."""
        result: Dict[int, float] = {}
        for depth in range(self.max_depth):
            level = [n for n in self.nodes.values() if n.depth == depth and not n.is_ending]
            if level:
                result[depth] = sum(len(n.children) for n in level) / len(level)
        return result

    def endings(self) -> List[str]:
        """Endings that are reachable inside the expanded tree."""
        found = []
        for n in self.nodes.values():
            for f in n.facts:
                if f.startswith("end:") and f not in found:
                    found.append(f)
        return found

    def path_labels(self, node_id: int) -> List[str]:
        labels = []
        while self.nodes[node_id].parent is not None:
            labels.append(self.nodes[node_id].action.label)
            node_id = self.nodes[node_id].parent
        return labels[::-1]
