"""Response validation and failure preservation checks."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.response import load_response, parse_response, Recommendation
from agent import inference, pipeline
from fixtures import ROOM_SUMMARIES
from agent.integrations import openrouter
import httpx


def fixture():
    return {"summary": "Bedroom is warm", "room_summaries": dict(ROOM_SUMMARIES)}


class ResponseTests(unittest.IsolatedAsyncioTestCase):
    def test_load_and_extract_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inference.json"
            path.write_text(json.dumps({"content": json.dumps(fixture())}))
            response = load_response(path)
            self.assertEqual(response.summary, fixture()["summary"])
            self.assertEqual(response.room_summaries, ROOM_SUMMARIES)
            self.assertEqual(response.model_dump(), fixture())

    def test_rejects_missing_summary_wrong_types_extra_fields_and_non_json(self):
        missing = fixture()
        del missing["summary"]
        wrong = fixture()
        wrong["summary"] = 42
        extra = fixture()
        extra["execute"] = True
        for value in [missing, wrong, extra, [], {"summary": "incomplete"},
                      {**fixture(), "changes": []}, {**fixture(), "missing_information": []}]:
            with self.assertRaises(ValidationError):
                parse_response(json.dumps(value))
        with self.assertRaises(ValidationError):
            parse_response('```json\n{}\n```')

    def test_room_summaries_are_required_short_and_nonempty(self):
        missing_rooms = fixture()
        del missing_rooms['room_summaries']
        missing_room = fixture()
        del missing_room['room_summaries']['bedroom']
        invalid = [missing_rooms]
        for text in ['', '   ', 'x' * 131, None, 42]:
            value = fixture()
            value['room_summaries']['kitchen'] = text
            invalid.append(value)
        unknown = fixture()
        unknown['room_summaries']['garage'] = 'No data available'
        with self.assertRaises(ValueError):
            parse_response(json.dumps(unknown), ROOM_SUMMARIES)
        with self.assertRaises(ValueError):
            parse_response(json.dumps(missing_room), ROOM_SUMMARIES)
        for value in invalid:
            with self.assertRaises(ValidationError):
                parse_response(json.dumps(value))

    def test_descriptive_room_summary_fits_schema_and_device_payload(self):
        from agent.integrations.mqtt import display_payload
        value = fixture()
        text = ('Warm and stuffy while occupied. Requested the fan on; '
                'humidity looks comfortable. The demo still reports the fan off.')
        value['room_summaries']['bedroom'] = text
        result = parse_response(json.dumps(value), ROOM_SUMMARIES)
        payload, truncated = display_payload(result.room_summaries['bedroom'], '2026-12-11T00:00:00Z')
        self.assertFalse(truncated)
        self.assertEqual(json.loads(payload)['text'], text)
        value['room_summaries']['bedroom'] = 'x' * 130
        self.assertEqual(len(parse_response(json.dumps(value)).room_summaries['bedroom']), 130)

    async def test_bad_json_preserves_previous_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prompt = root / "prompt.txt"
            prompt.write_text("Return JSON")
            saved = root / "inference.json"
            saved.write_text("previous result")
            with patch.object(inference, "complete", AsyncMock(return_value={"content": "not JSON"})):
                code = await pipeline.run_inference({"context": "Bedroom", "fetched_at": "now"},
                                             root, prompt, "secret", "model", 1, 100)
            self.assertEqual(code, 1)
            self.assertEqual(saved.read_text(), "previous result")
            self.assertFalse(json.loads((root / "inference_status.json").read_text())["ok"])

    async def test_schema_sent_to_provider(self):
        real_client = httpx.AsyncClient
        def handler(request):
            body = json.loads(request.content)
            self.assertTrue(body["response_format"]["json_schema"]["strict"])
            self.assertEqual(body["response_format"]["json_schema"]["schema"], Recommendation.model_json_schema())
            self.assertEqual(set(body["response_format"]["json_schema"]["schema"]["properties"]),
                             {"summary", "room_summaries"})
            self.assertTrue(body["provider"]["require_parameters"])
            return httpx.Response(200, json={"choices": [{"finish_reason": "stop",
                "message": {"content": json.dumps(fixture())}}]})
        with patch.object(openrouter.httpx, "AsyncClient", side_effect=lambda **kwargs:
                          real_client(transport=httpx.MockTransport(handler), **kwargs)):
            await openrouter.complete("key", "model", [], 1, 2048,
                                      response_schema=Recommendation.model_json_schema())

    async def test_openrouter_tool_selection_is_not_forced_into_summary_json(self):
        real_client = httpx.AsyncClient
        seen = []
        call = {'id':'call-1','type':'function','function':{'name':'set_target','arguments':'{"value":"on"}'}}
        def handler(request):
            body = json.loads(request.content)
            seen.append(body)
            if body['tool_choice'] == 'auto':
                self.assertNotIn('response_format', body)
                return httpx.Response(200, json={'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[call]}}]})
            self.assertIn('response_format',body)
            return httpx.Response(200,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(fixture())}}]})
        tools = [{'type':'function','function':{'name':'set_target','parameters':{'type':'object'}}}]
        with patch.object(openrouter.httpx,'AsyncClient',side_effect=lambda **kwargs:real_client(transport=httpx.MockTransport(handler),**kwargs)):
            result = await openrouter.complete('key','deepseek/deepseek-v4.1-flash-1017',[],1,2048,response_schema=Recommendation.model_json_schema(),tools=tools)
            self.assertEqual(result['tool_calls'],[call])
            final = await openrouter.complete('key','deepseek/deepseek-v4.1-flash-1017',[],1,2048,response_schema=Recommendation.model_json_schema(),tools=tools,tool_choice='none')
            self.assertEqual(parse_response(final['content']).summary,fixture()['summary'])
