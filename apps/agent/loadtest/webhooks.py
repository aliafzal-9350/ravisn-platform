"""Can the platform take 200 WhatsApp deliveries a second and answer Meta within 150 ms? (PR-1, PR-2)

    pip install locust
    META_APP_SECRET=... locust -f loadtest/webhooks.py --headless -u 200 -r 50 -t 1m --host https://staging.example.com

Run it against a test server that is built like the real one, from another
machine: on a laptop the test and the server compete for the same processor.
Each simulated user sends one signed message a second, from an invented
customer to a phone number that no workspace owns. So the queue drops them:
no chat is created, no AI is asked and nobody gets a message.
"""
import hashlib
import hmac
import json
import os
import time
import uuid
from typing import Any

from locust import HttpUser, poisson, events, task

SECRET = os.environ["META_APP_SECRET"].encode()
MAX_P95_MS = 150


class Meta(HttpUser):
    wait_time = poisson(1)

    @task
    def deliver(self) -> None:
        body = json.dumps({"object": "whatsapp_business_account", "entry": [{"id": "load-test", "changes": [{"field": "messages", "value": {
            "messaging_product": "whatsapp",
            "metadata": {"display_phone_number": "0", "phone_number_id": "load-test"},
            "contacts": [{"wa_id": "0", "profile": {"name": "Load test"}}],
            "messages": [{"id": f"wamid.LOAD{uuid.uuid4().hex}", "from": "0", "timestamp": str(int(time.time())), "type": "text", "text": {"body": "Load test"}}],
        }}]}]}).encode()
        signature = hmac.new(SECRET, body, hashlib.sha256).hexdigest()
        self.client.post("/api/v1/webhooks/meta", data=body, headers={"Content-Type": "application/json", "X-Hub-Signature-256": f"sha256={signature}"})


@events.quitting.add_listener
def judge(environment: Any, **_kwargs: Any) -> None:
    total = environment.stats.total
    p95 = total.get_response_time_percentile(0.95)
    passed = total.num_requests > 0 and total.num_failures == 0 and p95 <= MAX_P95_MS
    print(f"{'PASSED' if passed else 'FAILED'}: {total.num_requests} deliveries, {total.total_rps:.0f}/s, "
          f"{total.num_failures} refused, 95% answered within {p95:.0f} ms (target {MAX_P95_MS} ms)")
    environment.process_exit_code = 0 if passed else 1
