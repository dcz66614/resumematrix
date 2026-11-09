"""Deterministic Mock Tool registry (P019 T004, stdlib only).

Every tool call in the restricted engine is served from the frozen
Tool Contract ``mock_result`` -- a fixed payload and a fixed status
(``ok`` / ``error``). There is no network access, no real service,
no side effect. Tool identity is the stable ``operation_id``; the
display ``tool_name`` may have changed across versions (M05) and is
never used to identify a tool.

Each call is recorded as a :class:`MockToolCall` (sequence number,
node, tool name, operation_id, parameters, mock status/payload, and
the state keys the call wrote). The registry keeps the full call
log, so a trace's ``mock_tool_calls`` field is a complete, auditable
record of every tool invocation on the resume path.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field


@dataclass(frozen=True)
class MockToolCall:
    """One recorded Mock Tool invocation (plain JSON data)."""

    seq: int
    node_id: str
    tool_name: str
    operation_id: str
    parameters: dict
    mock_status: str
    mock_payload: dict
    writes: tuple = ()

    def to_dict(self):
        return {
            "seq": self.seq,
            "node_id": self.node_id,
            "tool_name": self.tool_name,
            "operation_id": self.operation_id,
            "parameters": copy.deepcopy(self.parameters),
            "mock_status": self.mock_status,
            "mock_payload": copy.deepcopy(self.mock_payload),
            "writes": list(self.writes),
        }


class MockToolRegistry:
    """Lookup of frozen tool contracts by ``operation_id`` + call log."""

    def __init__(self, tool_contracts):
        self._by_operation = {}
        self._by_name = {}
        for contract in tool_contracts or []:
            if not isinstance(contract, dict):
                continue
            op = contract.get("operation_id")
            if op and op not in self._by_operation:
                self._by_operation[op] = contract
            name = contract.get("tool_name")
            if name and name not in self._by_name:
                self._by_name[name] = contract
        self.calls: list = []

    @property
    def operation_ids(self):
        """Operation ids the engine is allowed to call, sorted."""
        return sorted(self._by_operation)

    def contract_for_operation(self, operation_id):
        """Contract for an operation_id, or ``None`` (identity lost)."""
        return self._by_operation.get(operation_id)

    def contract_for_name(self, tool_name):
        """Contract for a display name (informational only)."""
        return self._by_name.get(tool_name)

    def call(self, node_id, operation_id, parameters, writes=()):
        """Serve one Mock Tool call and record it.

        Returns ``(contract, payload, status)``; ``contract`` is
        ``None`` when the operation_id is not in the registry (the
        caller must block, never invent a result). The payload is a
        deep copy of the contract's fixed ``mock_result.payload``.
        """
        contract = self._by_operation.get(operation_id)
        if contract is None:
            return None, None, None
        mock = contract.get("mock_result") or {}
        payload = copy.deepcopy(mock.get("payload"))
        status = mock.get("status")
        record = MockToolCall(
            seq=len(self.calls) + 1,
            node_id=node_id,
            tool_name=contract.get("tool_name"),
            operation_id=operation_id,
            parameters=copy.deepcopy(parameters),
            mock_status=status,
            mock_payload=copy.deepcopy(payload),
            writes=tuple(writes),
        )
        self.calls.append(record)
        return contract, payload, status

    def to_list(self):
        """The full call log as plain JSON data, in call order."""
        return [call.to_dict() for call in self.calls]
