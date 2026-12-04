from dataclasses import dataclass
from enum import IntEnum
import time
from typing import Callable

from pydantic import BaseModel, ConfigDict, ValidationError


class Risk(IntEnum):
    LOW = 0
    MEDIUM = 1
    HIGH = 2


class Inputs(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    schema: type[Inputs]
    action: Callable
    risk: Risk = Risk.LOW
    permission: str = ""
    timeout: int = 10


@dataclass(frozen=True)
class Proposal:
    tool: Tool
    inputs: Inputs
    expires: float

    @property
    def detail(self):
        return f"{self.tool.description}\n" + "\n".join(
            f"{name}: {value}" for name, value in self.inputs.model_dump().items())


@dataclass(frozen=True)
class Result:
    status: str
    message: str


class Registry:
    def __init__(self, store):
        self.store = store
        self.tools = {}

    def add(self, tool):
        if tool.name in self.tools:
            raise ValueError(f"Duplicate tool: {tool.name}")
        self.tools[tool.name] = tool

    def describe(self):
        return [{"name": item.name, "description": item.description,
                 "parameters": item.schema.model_json_schema()} for item in self.tools.values()]

    def propose(self, name, params):
        tool = self.tools.get(name)
        if tool is None:
            raise ValueError("Unknown tool.")
        try:
            inputs = tool.schema.model_validate(params)
        except ValidationError as exc:
            fields = ", ".join(".".join(map(str, item["loc"])) for item in exc.errors())
            raise ValueError(f"Invalid tool arguments ({fields}).") from None
        return Proposal(tool, inputs, time.monotonic() + 90)

    def execute(self, proposal, cancel, approved=False):
        tool = proposal.tool
        if cancel.is_set() or time.monotonic() > proposal.expires:
            result = Result("cancelled", "Action expired or was stopped.")
        elif tool.permission and not self.store.kv("permission").get(tool.permission, False):
            result = Result("denied", f"Enable {tool.permission} in Permissions before continuing.")
        elif tool.risk >= Risk.MEDIUM and not approved:
            return Result("confirmation", proposal.detail)
        else:
            try:
                deadline = time.monotonic() + tool.timeout
                message = tool.action(proposal.inputs, cancel, deadline)
                if cancel.is_set() or time.monotonic() > deadline:
                    result = Result("interrupted", "The action was interrupted or exceeded its time limit. Check its outcome before retrying.")
                else:
                    result = Result("completed", message)
            except (OSError, RuntimeError, ValueError) as exc:
                result = Result("failed", str(exc))
            except Exception as exc:
                result = Result("failed", f"{tool.name} failed ({type(exc).__name__}).")
        self.store.log(tool.name, result.status)
        return result
