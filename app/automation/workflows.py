from typing import Annotated, Literal

from pydantic import Field, model_validator

from app.security.tools import Inputs


class Condition(Inputs):
    metric: Literal["cpu", "ram", "disk", "battery"]
    comparison: Literal["above", "below"]
    value: Annotated[int, Field(ge=0, le=100)]

    def matches(self, telemetry):
        actual = telemetry.get(self.metric)
        return actual is not None and (actual >= self.value if self.comparison == "above"
                                       else actual <= self.value)


class Step(Inputs):
    tool: str = ""
    arguments: dict = Field(default_factory=dict)
    delay: Annotated[int, Field(ge=0, le=300)] = 0
    condition: Condition | None = None

    @model_validator(mode="after")
    def action_required(self):
        if not self.tool and not self.delay:
            raise ValueError("Each step requires an action or delay.")
        return self


class Workflow(Inputs):
    name: Annotated[str, Field(min_length=1, max_length=80)]
    voice: Annotated[str, Field(max_length=150)] = ""
    every_minutes: Annotated[int, Field(ge=0, le=525600)] = 0
    trigger: Condition | None = None
    process: Annotated[str, Field(max_length=150)] = ""
    steps: Annotated[list[Step], Field(min_length=1, max_length=20)]

    def validate_tools(self, registry):
        for step in self.steps:
            if step.tool:
                registry.propose(step.tool, step.arguments)

    def preview(self, registry):
        lines = [self.name]
        for index, step in enumerate(self.steps, 1):
            parts = []
            if step.condition:
                parts.append(f"If {step.condition.metric} is {step.condition.comparison} {step.condition.value}%")
            if step.delay:
                parts.append(f"wait {step.delay}s")
            if step.tool:
                tool = registry.tools[step.tool]
                parts.append(f"{tool.description} · {step.arguments}")
                if tool.risk:
                    parts.append("desktop confirmation required")
            lines.append(f"{index}. " + " → ".join(parts))
        return "\n".join(lines)


class Triggers:
    def __init__(self):
        self.next_run = {}
        self.matches = {}

    def due(self, workflows, metrics, now):
        for key in set(self.next_run) - workflows.keys():
            self.next_run.pop(key, None)
            self.matches.pop(key, None)
        for key, values in workflows.items():
            workflow = Workflow.model_validate(values)
            should_run = False
            signature = (key, workflow.every_minutes, str(workflow.trigger), workflow.process)
            if workflow.every_minutes:
                deadline = self.next_run.setdefault(key, (signature, now + workflow.every_minutes * 60))
                if deadline[0] != signature or now >= deadline[1]:
                    self.next_run[key] = (signature, now + workflow.every_minutes * 60)
                    should_run = deadline[0] == signature
            if workflow.trigger or workflow.process:
                threshold = not workflow.trigger or workflow.trigger.matches(metrics)
                found = not workflow.process or any(
                    (row.get("name") or "").casefold() == workflow.process.casefold()
                    for row in metrics.get("processes", [])
                )
                value = threshold and found
                previous = self.matches.get(key, (signature, False))
                self.matches[key] = (signature, value)
                should_run |= value and previous != (signature, True)
            if should_run:
                yield workflow
