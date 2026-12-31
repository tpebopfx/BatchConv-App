"""Only stable codes may cross a provider boundary."""


class ContractError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
