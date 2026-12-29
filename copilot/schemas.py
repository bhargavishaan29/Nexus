from dataclasses import dataclass


@dataclass
class Evidence:

    id: str
    tool: str
    status: str
    data: list
