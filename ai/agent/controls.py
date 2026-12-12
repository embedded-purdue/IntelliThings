"""Discover MCP controls and restrict execution to configured, visible actuators."""

import json
import os
from pathlib import Path

import yaml

from agent.storage import timestamp, write_json
from agent import demo_intents

TURN_ON = "intent__HassTurnOn"
MAX_ACTIONS = 8
CONFIG = Path(__file__).resolve().parents[1] / "config/allowed_actuators.json"


def context_entities(text):
    # HA GetLiveContext currently returns a heading followed by YAML entities.
    start = text.find("\n- names:")
    if start < 0:
        return []
    entities = yaml.safe_load(text[start:])
    return entities if isinstance(entities, list) else []


def visible_actuators(context, configured):
    entities = context_entities(context)
    visible, missing = [], []
    for actuator in configured:
        matches = [
            e
            for e in entities
            if isinstance(e, dict)
            and e.get("domain") == actuator["domain"]
            and actuator["name"] in str(e.get("names", "")).split(", ")
        ]
        if len(matches) == 1 and matches[0].get("state") in ("on", "off"):
            visible.append({**actuator, "state": matches[0]["state"]})
        else:
            missing.append(actuator)
    return visible, missing


class Controller:
    def __init__(self, session, output_dir):
        self.session = session
        self.output_dir = output_dir
        self.inventory = {}
        self.tools = []
        self.actions = []

    async def discover(self, snapshot):
        if os.getenv("DEMO_INTENTS_ENABLED") == "1":
            controls, self.tools = await demo_intents.discover()
            self.inventory = {
                "requested_state_controls": controls,
                "mode": "intent_only",
                "visible_actuators": [],
                "demo_state_id": snapshot.get("demo_state_id"),
            }
            write_json(
                self.output_dir / "actuators.json",
                {
                    "input_fetched_at": snapshot["fetched_at"],
                    **self.inventory,
                    "llm_tools": self.tools,
                },
            )
            self.save_actions()
            return
        advertised = []
        cursor = None
        while True:
            page = await self.session.list_tools(cursor=cursor)
            advertised.extend(page.tools)
            cursor = page.nextCursor
            if not cursor:
                break
        visible, missing = visible_actuators(
            snapshot["context"], json.loads(CONFIG.read_text())
        )
        self.inventory = {
            "visible_actuators": visible,
            "missing_actuators": missing,
            "advertised_tools": [t.name for t in advertised],
        }
        tool = next((t for t in advertised if t.name == TURN_ON), None)
        if tool and visible:
            schema = tool.inputSchema
            if not {"name", "domain"}.issubset(schema.get("properties", {})):
                raise ValueError(
                    "HassTurnOn schema no longer supports name/domain targeting"
                )
            # Narrow the advertised API to named, configured targets. Never area-wide calls.
            self.tools = [
                {
                    "type": "function",
                    "function": {
                        "name": TURN_ON,
                        "description": tool.description,
                        "parameters": {
                            "type": "object",
                            "additionalProperties": False,
                            "required": ["name", "domain"],
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "enum": [a["name"] for a in visible],
                                },
                                "domain": {
                                    "type": "array",
                                    "minItems": 1,
                                    "maxItems": 1,
                                    "items": {
                                        "type": "string",
                                        "enum": sorted({a["domain"] for a in visible}),
                                    },
                                },
                            },
                        },
                    },
                }
            ]
        write_json(
            self.output_dir / "actuators.json",
            {
                "input_fetched_at": snapshot["fetched_at"],
                **self.inventory,
                "turn_on_available": bool(self.tools),
                "llm_tools": self.tools,
            },
        )
        self.save_actions()

    def save_actions(self):
        write_json(
            self.output_dir / "actions.json",
            {"updated_at": timestamp(), "actions": self.actions},
        )

    def validate(self, call):
        """Validate a proposed action without executing or journaling it."""
        if (
            not isinstance(call, dict)
            or not isinstance(call.get("id"), str)
            or not call["id"]
        ):
            raise ValueError("Tool call requires an ID")
        function = call.get("function", {})
        if not isinstance(function, dict):
            raise ValueError("Invalid tool function")
        args = json.loads(function.get("arguments", "{}"))
        if (
            function.get("name") == demo_intents.TOOL
            and self.inventory.get("mode") == "intent_only"
        ):
            demo_intents.service_call(args, self.inventory["requested_state_controls"])
            self.check_target(args)
            return args
        if function.get("name") != TURN_ON or not self.tools:
            raise ValueError("Tool is not permitted")
        if not isinstance(args, dict) or set(args) != {"name", "domain"}:
            raise ValueError("A precise actuator name and domain are required")
        matches = [
            a
            for a in self.inventory["visible_actuators"]
            if args["name"] == a["name"] and args["domain"] == [a["domain"]]
        ]
        if len(matches) != 1:
            raise ValueError("Actuator is not configured and visible in MCP context")
        self.check_target(args)
        return args

    @staticmethod
    def target(args):
        return args.get("entity_id") or (args["name"], tuple(args["domain"]))

    def check_target(self, args):
        if len(self.actions) >= MAX_ACTIONS:
            raise ValueError("Action budget exhausted")
        if any(self.target(a["arguments"]) == self.target(args) for a in self.actions):
            raise ValueError("Duplicate actuator target in this cycle")

    def validate_batch(self, calls):
        """Reject invalid or conflicting batches before any side effects."""
        if not isinstance(calls, list) or not 1 <= len(calls) <= MAX_ACTIONS:
            raise ValueError("Expected one to eight tool calls")
        targets, ids = set(), set()
        for call in calls:
            args = self.validate(call)
            target = self.target(args)
            if target in targets or call["id"] in ids:
                raise ValueError("Duplicate tool ID or actuator target")
            targets.add(target)
            ids.add(call["id"])

    async def execute(self, call):
        args = self.validate(call)
        if call["function"]["name"] == demo_intents.TOOL:
            record = {
                "tool": demo_intents.TOOL,
                "arguments": args,
                "started_at": timestamp(),
                "status": "pending",
            }
            self.actions.append(record)
            self.save_actions()
            try:
                result = await demo_intents.execute(
                    args, self.inventory["requested_state_controls"]
                )
                record.update(status=result["status"], result=result)
                return result
            except BaseException:
                record["status"] = "unknown"
                raise
            finally:
                self.save_actions()
        record = {
            "tool": TURN_ON,
            "arguments": args,
            "started_at": timestamp(),
            "status": "pending",
        }
        self.actions.append(record)
        self.save_actions()  # Persist intent before performing a side effect.
        try:
            result = await self.session.call_tool(TURN_ON, arguments=args)
            payload = result.model_dump(mode="json", exclude_none=True)
            failed = result.isError
            for block in result.content:
                if block.type == "text":
                    try:
                        value = json.loads(block.text)
                    except ValueError:
                        continue
                    if isinstance(value, dict):
                        data = value.get("data", {})
                        if (
                            value.get("success") is False
                            or value.get("error")
                            or value.get("response_type") == "error"
                            or (isinstance(data, dict) and data.get("failed"))
                        ):
                            failed = True
            record.update(status="error" if failed else "returned", result=payload)
            return {"status": record["status"], "mcp_result": payload}
        except BaseException:
            # A transport timeout may occur after HA applied the action. Never retry it.
            record["status"] = "unknown"
            raise
        finally:
            self.save_actions()
