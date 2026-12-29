"""Timeline and child-sequence serialization stored inside the project manifest."""
from timeline.model.entities import Sequence


class TimelineRepository:
    def save(self, project, sequence: Sequence) -> None:
        """Save the primary timeline (legacy project.timeline field)."""
        project.timeline = sequence.to_dict()

    def load(self, project) -> Sequence | None:
        """Load the primary timeline, preserving compatibility with schema v1 projects."""
        if not project.timeline:
            return None
        return Sequence.from_dict(project.timeline)

    def save_sequence(self, project, sequence: Sequence, *, primary: bool = False) -> None:
        """Store a sequence by stable ID; optionally make it the primary timeline."""
        if primary:
            self.save(project, sequence)
        else:
            project.sequences[sequence.id] = sequence.to_dict()

    def load_sequence(self, project, sequence_id: str) -> Sequence | None:
        """Resolve a sequence from the registry or the legacy primary timeline."""
        raw = project.sequences.get(sequence_id)
        if raw is None and project.timeline.get("id") == sequence_id:
            raw = project.timeline
        if raw is None:
            return None
        sequence = Sequence.from_dict(raw)
        if sequence.id != sequence_id:
            raise ValueError(
                f"Project sequence registry key {sequence_id} does not match sequence ID {sequence.id}."
            )
        return sequence

    def load_sequence_lookup(self, project) -> dict[str, Sequence]:
        """Load all registered sequences and include the primary timeline."""
        result = {
            sequence_id: self.load_sequence(project, sequence_id)
            for sequence_id in project.sequences
        }
        if project.timeline:
            primary = Sequence.from_dict(project.timeline)
            result[primary.id] = primary
        return result
