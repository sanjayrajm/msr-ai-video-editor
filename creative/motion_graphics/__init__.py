"""Capability contracts for reusable motion-graphics templates."""
from dataclasses import dataclass


@dataclass(frozen=True)
class MotionGraphicsCapability:
    template_id: str
    name: str
    version: int = 1
    supports_alpha: bool = True
    supported_parameters: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.template_id.strip() or not self.name.strip() or self.version < 1:
            raise ValueError("Invalid motion-graphics capability")
        if len(set(self.supported_parameters)) != len(self.supported_parameters):
            raise ValueError("Motion-graphics parameters must be unique")
