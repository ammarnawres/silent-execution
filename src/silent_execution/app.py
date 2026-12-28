"""Composition de l'application : seul endroit où moteur, calculatrice et dashboard se croisent."""

from __future__ import annotations

from dataclasses import dataclass

from .core.engine import IncidentTrigger, SimulationEngine
from .ui.calculator.theme import Preferences
from .ui.calculator.window import CalculatorWindow
from .ui.dashboard.window import DashboardWindow


@dataclass(slots=True)
class Application:
    engine: SimulationEngine
    calculator: CalculatorWindow
    dashboard: DashboardWindow


def compose(preferences: Preferences | None = None) -> Application:
    engine = SimulationEngine()
    calculator = CalculatorWindow(IncidentTrigger(engine), preferences)

    def show_calculator() -> None:
        calculator.show()
        calculator.raise_()
        calculator.activateWindow()

    # L'autorisation de restaurer n'est remise qu'une fois, et uniquement au dashboard.
    dashboard = DashboardWindow(engine, engine.issue_restore_authority(), show_calculator)
    return Application(engine, calculator, dashboard)
