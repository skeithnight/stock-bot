import pytest
from pydantic import ValidationError
from idx_alpha.capabilities.models import (
    CapabilityDefinition,
    LifecycleState,
    CapabilityCategory,
    OwnershipMetadata,
    AiDiscoveryMetadata,
    AiDiscoveryExample,
    ExecutionMetadata,
    RoutingMetadata,
    ProviderRouting
)

def test_valid_model():
    cap = CapabilityDefinition(
        capability_id="test.cap",
        version="1.0.0",
        category=CapabilityCategory.MARKET_DATA,
        lifecycle=LifecycleState.ACTIVE,
        ownership=OwnershipMetadata(team="test", maintainer="test"),
        ai_discovery=AiDiscoveryMetadata(
            description="desc",
            context="ctx",
            examples=[AiDiscoveryExample(input={"k": "v"})]
        ),
        execution=ExecutionMetadata(
            timeout_seconds=10,
            retry_policy="none",
            max_retries=0,
            idempotent=True
        ),
        routing=RoutingMetadata(
            strategy="random",
            providers=[ProviderRouting(id="prov", tier="primary")]
        ),
        inputs_schema={},
        outputs_schema={}
    )
    assert cap.is_executable is True

def test_removed_model_not_executable():
    cap = CapabilityDefinition(
        capability_id="test.cap",
        version="1.0.0",
        category=CapabilityCategory.MARKET_DATA,
        lifecycle=LifecycleState.REMOVED,
        ownership=OwnershipMetadata(team="test", maintainer="test"),
        ai_discovery=AiDiscoveryMetadata(
            description="desc",
            context="ctx",
            examples=[AiDiscoveryExample(input={"k": "v"})]
        ),
        execution=ExecutionMetadata(
            timeout_seconds=10,
            retry_policy="none",
            max_retries=0,
            idempotent=True
        ),
        routing=RoutingMetadata(
            strategy="random",
            providers=[ProviderRouting(id="prov", tier="primary")]
        ),
        inputs_schema={},
        outputs_schema={}
    )
    assert cap.is_executable is False

def test_extra_fields_forbidden():
    with pytest.raises(ValidationError):
        CapabilityDefinition(
            capability_id="test.cap",
            version="1.0.0",
            category=CapabilityCategory.MARKET_DATA,
            lifecycle=LifecycleState.ACTIVE,
            ownership=OwnershipMetadata(team="test", maintainer="test"),
            ai_discovery=AiDiscoveryMetadata(
                description="desc",
                context="ctx",
                examples=[AiDiscoveryExample(input={"k": "v"})]
            ),
            execution=ExecutionMetadata(
                timeout_seconds=10,
                retry_policy="none",
                max_retries=0,
                idempotent=True
            ),
            routing=RoutingMetadata(
                strategy="random",
                providers=[ProviderRouting(id="prov", tier="primary")]
            ),
            inputs_schema={},
            outputs_schema={},
            unknown_field="should fail"
        )
