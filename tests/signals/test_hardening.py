import pytest
import time
import json
import hashlib
from unittest.mock import Mock, patch
from idx_alpha.signals.operation import SignalGenerateOperation
from idx_alpha.signals.models import SignalSpec, ExecutionModel
from idx_alpha.artifacts.models import ArtifactType, ArtifactStatus, ArtifactMetadata
from idx_alpha.artifacts.registry import ArtifactRegistry
from idx_alpha.signals.ast import VariableNode, BinaryOpNode
from idx_alpha.signals.validator import ASTValidator
from idx_alpha.signals.exceptions import ASTLimitExceededError
from idx_alpha.signals.operators import OperatorRegistry
from idx_alpha.signals.models import DSLType

# Group 1: DSL Version Hashing
def test_dsl_version_hashing(tmp_path):
    registry = Mock(spec=ArtifactRegistry)
    loader = Mock()
    writer = Mock()
    op_reg = Mock()
    op = SignalGenerateOperation(registry, loader, writer, op_reg, {"price"})
    
    spec1 = SignalSpec(
        dataset_id="ds1",
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="price.close",
        parameters={},
        dsl_version="1.0",
        author="test"
    )
    
    spec2 = SignalSpec(
        dataset_id="ds1",
        execution_model=ExecutionModel.EXPRESSION_DSL,
        logic="price.close",
        parameters={},
        dsl_version="2.0",
        author="test"
    )
    
    # We mock register_artifact to see what spec_hash it receives
    def capture_hash(type, spec_hash, payload, path):
        return ArtifactMetadata(
            artifact_id="test", type=type, status=ArtifactStatus.READY,
            spec_hash=spec_hash, metadata_payload=payload, storage_path=path,
            created_at="now", updated_at="now"
        )
    
    registry.register_artifact.side_effect = capture_hash
    
    op.execute(spec1)
    hash1 = registry.register_artifact.call_args_list[0][1]["spec_hash"]
    
    op.execute(spec2)
    hash2 = registry.register_artifact.call_args_list[1][1]["spec_hash"]
    
    assert hash1 != hash2, "Different DSL versions must produce different hashes"

# Group 2: Concurrent BUILDING
def test_concurrent_ready():
    registry = Mock(spec=ArtifactRegistry)
    loader = Mock()
    writer = Mock()
    op_reg = Mock()
    op = SignalGenerateOperation(registry, loader, writer, op_reg, {"price"})
    
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.READY,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    spec = SignalSpec(dataset_id="ds", execution_model=ExecutionModel.EXPRESSION_DSL, logic="price.close", dsl_version="1.0", author="test")
    
    res = op.execute(spec)
    assert res == "sig1"
    registry.transition_status.assert_not_called()

def test_concurrent_building_to_ready():
    registry = Mock(spec=ArtifactRegistry)
    loader = Mock()
    writer = Mock()
    op_reg = Mock()
    op = SignalGenerateOperation(registry, loader, writer, op_reg, {"price"}, build_wait_timeout_seconds=2, poll_interval_seconds=0.1)
    
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.BUILDING,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    # Mock validate_artifact_exists to first return BUILDING, then READY
    registry.get_artifact.side_effect = [
        ArtifactMetadata(artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.BUILDING, spec_hash="hash", metadata_payload={}, storage_path="", created_at="", updated_at=""),
        ArtifactMetadata(artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.READY, spec_hash="hash", metadata_payload={}, storage_path="", created_at="", updated_at="")
    ]
    
    spec = SignalSpec(dataset_id="ds", execution_model=ExecutionModel.EXPRESSION_DSL, logic="price.close", dsl_version="1.0", author="test")
    
    res = op.execute(spec)
    assert res == "sig1"
    # Should not transition to BUILDING
    registry.transition_status.assert_not_called()

def test_concurrent_building_to_failed():
    registry = Mock(spec=ArtifactRegistry)
    loader = Mock()
    writer = Mock()
    op_reg = Mock()
    op = SignalGenerateOperation(registry, loader, writer, op_reg, {"price"}, build_wait_timeout_seconds=2, poll_interval_seconds=0.1)
    
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.BUILDING,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    registry.get_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.FAILED,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    spec = SignalSpec(dataset_id="ds", execution_model=ExecutionModel.EXPRESSION_DSL, logic="price.close", dsl_version="1.0", author="test")
    
    with pytest.raises(RuntimeError, match="failed during concurrent generation"):
        op.execute(spec)

def test_concurrent_building_timeout():
    registry = Mock(spec=ArtifactRegistry)
    loader = Mock()
    writer = Mock()
    op_reg = Mock()
    op = SignalGenerateOperation(registry, loader, writer, op_reg, {"price"}, build_wait_timeout_seconds=1, poll_interval_seconds=0.2)
    
    registry.register_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.BUILDING,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    # Always building
    registry.get_artifact.return_value = ArtifactMetadata(
        artifact_id="sig1", type=ArtifactType.SIGNAL, status=ArtifactStatus.BUILDING,
        spec_hash="hash", metadata_payload={}, storage_path="",
        created_at="now", updated_at="now"
    )
    
    spec = SignalSpec(dataset_id="ds", execution_model=ExecutionModel.EXPRESSION_DSL, logic="price.close", dsl_version="1.0", author="test")
    
    with pytest.raises(TimeoutError, match="Timeout waiting"):
        op.execute(spec)

# Group 3: AST Limits
def build_tree(depth, width_per_level):
    if depth == 1:
        return VariableNode(namespace="price", field="close")
    
    # Simple binary ops to fan out
    # A full binary tree of depth D has 2^(D)-1 nodes. 
    # Depth 9 = 511 nodes. Depth 8 = 255 nodes.
    # To build exactly N nodes, we just build a left-heavy tree.
    pass

def test_ast_node_limit():
    validator = ASTValidator(OperatorRegistry(), {"price"}, max_depth=1000, max_nodes=500)
    
    def create_ast(nodes):
        # We need N nodes.
        # VariableNode is 1 node.
        # Each BinaryOpNode adds 1 node, plus right VariableNode (+2 total per iteration).
        # We start with 1 VariableNode. To get exactly `nodes` total:
        # Not easily doable strictly with binary ops if we want exactly N and N is even.
        # Wait, VariableNode = 1.
        # BinaryOp(left=Var, right=Var) = 3.
        # BinaryOp(left=BinaryOp, right=Var) = 5.
        # So we can generate exactly 499 if we use UnaryOps to pad!
        from idx_alpha.signals.ast import UnaryOpNode, LiteralNode
        
        # Start with literal (1)
        current = LiteralNode(value=1)
        for _ in range(nodes - 1):
            current = UnaryOpNode(operator="-", operand=current)
        return current

    # 500 should pass (Wait, operators need to exist. OperatorRegistry has "-")
    op_reg = OperatorRegistry()
    
    # Mocking validator operator checks for simplicity
    validator.operator_registry = Mock()
    from idx_alpha.signals.models import DSLType
    
    # Just mock _validate_node so we only test the limits logic
    with patch.object(ASTValidator, '_validate_node', return_value=DSLType.MATRIX):
        # 500 nodes (pass)
        validator.validate(create_ast(500))
        
        # 501 nodes (fail)
        with pytest.raises(ASTLimitExceededError, match="exceeded maximum of 500"):
            validator.validate(create_ast(501))

def test_ast_depth_limit():
    validator = ASTValidator(OperatorRegistry(), {"price"}, max_depth=50, max_nodes=1000)
    
    def create_ast(depth):
        from idx_alpha.signals.ast import UnaryOpNode, LiteralNode
        current = LiteralNode(value=1)
        for _ in range(depth - 1):
            current = UnaryOpNode(operator="-", operand=current)
        return current
        
    with patch.object(ASTValidator, '_validate_node', return_value=DSLType.MATRIX):
        validator.validate(create_ast(50))
        with pytest.raises(ASTLimitExceededError, match="depth exceeded maximum of 50"):
            validator.validate(create_ast(51))
