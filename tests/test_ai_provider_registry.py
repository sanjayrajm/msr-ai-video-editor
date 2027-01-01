"""Model catalog selection and capability validation tests."""
import pytest

from ai.models import ModelInfo
from ai.providers.registry import ModelRegistry


def test_registry_filters_models_and_lists_providers_stably():
    registry = ModelRegistry()
    local = ModelInfo("local", "Local Whisper", "1", "Whisper", "MIT", ("cpu",), True)
    remote = ModelInfo("remote", "Cloud Vision", "2", "Cloud", "Commercial", ("cpu",), False)
    gpu = ModelInfo("gpu", "GPU Vision", "1", "Vision", "Apache-2.0", ("cuda",), True)
    for model in (remote, gpu, local):
        registry.register(model)

    assert [item.id for item in registry.list_models()] == ["gpu", "local", "remote"]
    assert [item.id for item in registry.list_models(local_only=True)] == ["gpu", "local"]
    assert [item.id for item in registry.list_models(provider="whisper")] == ["local"]
    assert registry.list_providers() == ["Cloud", "Vision", "Whisper"]


def test_registry_selection_checks_hardware_and_local_only_explicitly():
    registry = ModelRegistry()
    registry.register(ModelInfo("cpu-model", "CPU model", "1", "test", "MIT", ("cpu",), True))
    registry.register(ModelInfo("cuda-model", "CUDA model", "1", "test", "MIT", ("cuda",), True))
    registry.register(ModelInfo("remote-model", "Remote model", "1", "remote", "Commercial", ("cpu",), False))

    assert registry.select("cpu-model", available_hardware={"CPU"}) .id == "cpu-model"
    with pytest.raises(ValueError, match="cuda"):
        registry.select("cuda-model", available_hardware={"cpu"})
    with pytest.raises(ValueError, match="local-only"):
        registry.select("remote-model", local_only=True)


def test_registry_validates_metadata_and_unregisters_models():
    registry = ModelRegistry()
    with pytest.raises(ValueError, match="license"):
        registry.register(ModelInfo("bad", "Bad", "1", "test", ""))
    with pytest.raises(ValueError, match="Provider"):
        registry.register(ModelInfo("bad-provider", "Bad", "1", " ", "MIT"))

    registry.register(ModelInfo("ok", "Okay", "1", "test", "MIT"))
    assert registry.get("ok").id == "ok"
    assert registry.unregister("ok") is True
    assert registry.unregister("ok") is False
    with pytest.raises(KeyError, match="Unknown AI model"):
        registry.get("missing")
