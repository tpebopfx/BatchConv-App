"""Execution provider abstractions for local and user-driven cloud handoff."""

from .base import ComputeProvider, ProviderCapabilities
from .colab_handoff import ColabNotebookProvider
from .local import LocalComputeProvider

__all__ = ["ComputeProvider", "ProviderCapabilities", "ColabNotebookProvider", "LocalComputeProvider"]
