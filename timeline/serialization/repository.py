"""Timeline serialization stored inside the project manifest."""
from timeline.model.entities import Sequence

class TimelineRepository:
    def save(self,project,sequence: Sequence) -> None: project.timeline=sequence.to_dict()
    def load(self,project) -> Sequence | None:
        if not project.timeline: return None
        return Sequence.from_dict(project.timeline)
