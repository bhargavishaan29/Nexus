import json
import os
from urllib.request import Request, urlopen


class ChatModel:

    def __init__(self):
        self.url = os.getenv(
            "NEXUS_MODEL_URL",
            "http://192.168.252.1:11434/v1"
        )

        self.model = os.getenv(
            "NEXUS_MODEL",
            "qwen2.5:1.5b"
        )

    def complete(self, system, payload):

        data = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": system
                },
                {
                    "role": "user",
                    "content": json.dumps(payload)
                }
            ],
            "temperature": 0,
            "stream": False,
            "response_format": {
                "type": "json_object"
            }
        }

        request = Request(
            self.url + "/chat/completions",
            data=json.dumps(data).encode(),
            headers={"Content-Type": "application/json"}
        )

        with urlopen(request, timeout=90) as response:
            result = json.load(response)

        content = result["choices"][0]["message"]["content"]

        return json.loads(content)
