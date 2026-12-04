"""Paquete modular de vistas y modales de IndiServ Analytica."""

from ui.workbench_shell import WorkbenchShellMixin
from ui.dashboard_tabs import DashboardMixin
from ui.diagnostico_views import DiagnosticoMixin
from ui.stress_y_arbol import StressYArbolMixin
from ui.modales import ModalesMixin

__all__ = [
    "WorkbenchShellMixin",
    "DashboardMixin",
    "DiagnosticoMixin",
    "StressYArbolMixin",
    "ModalesMixin",
]
