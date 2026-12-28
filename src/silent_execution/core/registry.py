"""Registre en mémoire des fichiers fictifs et de leur état."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from .model import FictionalFile, FileState, SimulationError, UnknownFileError


@dataclass(frozen=True, slots=True)
class Transition:
    before: FileState
    after: FileState

    @property
    def changed(self) -> bool:
        return self.before is not self.after


class FileRegistry:
    """Machine à deux états par fichier. L'état initial est mémorisé pour la preuve."""

    def __init__(self, files: Iterable[FictionalFile]) -> None:
        self._files: dict[str, FictionalFile] = {}
        for item in files:
            if item.file_id in self._files:
                raise SimulationError(f"Identifiant en double : {item.file_id}")
            self._files[item.file_id] = item
        self._states = dict.fromkeys(self._files, FileState.AVAILABLE)

    def __len__(self) -> int:
        return len(self._files)

    @property
    def files(self) -> tuple[FictionalFile, ...]:
        return tuple(self._files.values())

    def state(self, file_id: str) -> FileState:
        try:
            return self._states[file_id]
        except KeyError:
            raise UnknownFileError(f"Fichier fictif inconnu : {file_id}") from None

    def set_state(self, file_id: str, state: FileState) -> Transition:
        before = self.state(file_id)
        self._states[file_id] = state
        return Transition(before, state)

    @property
    def unavailable(self) -> int:
        """Nombre de fichiers *distincts* indisponibles, jamais un nombre de tentatives."""
        return sum(state is FileState.BLOCKED for state in self._states.values())

    @property
    def available(self) -> int:
        return len(self) - self.unavailable

    def blocked_ids(self) -> tuple[str, ...]:
        return tuple(k for k, state in self._states.items() if state is FileState.BLOCKED)
