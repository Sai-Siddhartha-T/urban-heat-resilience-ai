"""Nugen's documented v3 interface, with live model catalogue validation.

Contract: https://docs.nugen.in/api-reference/inference/generate-chat-completions
Catalogue also accepts the verified model_id/inference_ready response format.
"""
import httpx
from app.settings import get_settings
from app.services.llm.provider import BaseLLMProvider, build_prompt, extract_json_str


def available_model(data, model):
    return any((row.get('model_id') or row.get('id')) == model
               and row.get('inference_ready', row.get('is_active', True)) is True
               for row in data.get('models', []))


class NugenProvider(BaseLLMProvider):
    name = 'nugen'

    def get_model(self):
        return get_settings().nugen_model or None

    def is_configured(self):
        settings = get_settings()
        return bool(settings.nugen_api_key.get_secret_value() and settings.nugen_model)

    async def check_availability(self, client):
        settings = get_settings()
        if not self.is_configured():
            return False
        response = await client.get(settings.nugen_base_url + '/api/v3/models/base',
            headers={'Authorization': 'Bearer ' + settings.nugen_api_key.get_secret_value()}, timeout=settings.llm_timeout_seconds)
        response.raise_for_status()
        return available_model(response.json(), settings.nugen_model)

    async def complete(self, messages, client=None, tools=None):
        settings = get_settings()
        if not self.is_configured():
            raise ValueError('Nugen key and model are required.')
        async def execute(c):
            if not await self.check_availability(c):
                raise ValueError('Configured Nugen model is not inference-ready in its model catalogue.')
            body = {'model': settings.nugen_model, 'messages': messages, 'max_tokens': 1200,
                    'temperature': 0.1, 'stream': False, 'prompt_truncate_len': 12000}
            if tools:
                body.update(tools=tools, tool_choice='auto')
            response = await c.post(settings.nugen_base_url + '/api/v3/inference/chat/completions',
                headers={'Authorization': 'Bearer ' + settings.nugen_api_key.get_secret_value()},
                json=body, timeout=settings.llm_timeout_seconds)
            # Never include provider error bodies or credential-bearing requests in public errors.
            if response.status_code != 200:
                raise RuntimeError(f'Nugen completion HTTP {response.status_code}.')
            result = response.json()
            choices = result.get('choices', [])
            if not choices or not isinstance(choices[0].get('message'), dict):
                raise ValueError('Nugen returned an invalid completion envelope.')
            return choices[0]['message']
        if client is not None:
            return await execute(client)
        async with httpx.AsyncClient(follow_redirects=False) as c:
            return await execute(c)

    async def generate(self, message, facts, client=None):
        result = await self.complete([{'role':'user','content':build_prompt(message,facts)}], client)
        return extract_json_str(result.get('content') or '')


nugen_provider = NugenProvider()
