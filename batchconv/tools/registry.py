from collections.abc import Iterable

from ..core.errors import ContractError
from ..core.models import JobSpec, identifier
from .base import ToolModule


class ToolRegistry:
    def __init__(self, modules: Iterable[ToolModule]):
        self._modules = {}
        for module in modules:
            key = identifier(module.descriptor.module_id)
            if key in self._modules:
                raise ContractError("duplicate_module")
            self._modules[key] = module

    @property
    def descriptors(self):
        return tuple(module.descriptor for module in self._modules.values())

    def owner(self, operation_id: str) -> str:
        """Resolve legacy jobs that have an operation but no module identifier."""
        owners = [d.module_id for d in self.descriptors if operation_id in d.operations]
        if not owners:
            raise ContractError("unknown_operation")
        if len(owners) != 1:
            raise ContractError("ambiguous_operation")
        return owners[0]

    def resolve(self, module_id, operation_id):
        if not isinstance(module_id, str) or module_id not in self._modules:
            raise ContractError("unknown_module")
        module = self._modules[module_id]
        if operation_id not in module.descriptor.operations:
            raise ContractError("unknown_operation")
        return module

    def normalize(self, spec: JobSpec) -> JobSpec:
        return self.resolve(spec.module_id, spec.operation_id).validate(spec)

    def process(self, module_id, operation_id, profile, context):
        module = self.resolve(module_id, operation_id)
        candidate = module.run(profile, operation_id, context)
        module.verify(profile, candidate, context)


def builtins():
    from .converter.module import Converter
    from .encoder.module import Encoder

    return ToolRegistry((Converter(), Encoder()))
