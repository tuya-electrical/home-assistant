"""Read-only Tuya cloud transport. Store no device state on disk."""

from homeassistant.components.tuya.const import TUYA_CLIENT_ID
from tuya_sharing import CustomerDevice, Manager, SharingTokenListener
from tuya_sharing.mq import SharingMQ

from .const import CATEGORIES
from .model import points

ROOT = "/v1.0/m/life/ha/"


class Cloud(SharingTokenListener):
    def __init__(self, data, token_handler):
        self.token_handler = token_handler
        self.manager = Manager(
            TUYA_CLIENT_ID,
            data["user_code"],
            data["terminal_id"],
            data["endpoint"],
            data["token_info"],
            self,
        )
        self.api = self.manager.customer_api
        self.devices = {}
        self.specs = {}
        self.mq = None
        self.failed = 0

    def update_token(self, token_info):
        self.token_handler(token_info)

    def get(self, path, params=None):
        response = self.api.get(path, params)
        if not response or not response.get("success"):
            raise ValueError("Cloud request failed")
        return response["result"]

    def discover(self):
        for home in self.manager.home_repository.query_homes():
            for item in self.get(ROOT + "home/devices", {"homeId": home.id}):
                if item.get("category") not in CATEGORIES:
                    continue
                key = item["id"]
                if key in self.devices:
                    continue
                rows = self.get(
                    ROOT + key + "/energy/specifications", {"new_version": "true"}
                )
                spec = points(rows or [])
                if not spec:
                    self.failed += 1
                    continue
                self.devices[key] = CustomerDevice(
                    id=key,
                    category=item["category"],
                    name=item.get("name") or item["category"],
                    online=item.get("online", True),
                    support_local=False,
                )
                self.specs[key] = spec

    def snapshot(self):
        return {
            key: self.get(ROOT + key + "/energy/properties") or []
            for key in self.devices
        }

    def start(self, handler):
        # Only subscribe to the two selected categories via the standard-code topic.
        self.mq = SharingMQ(self.api, [], list(self.devices.values()))
        self.mq.add_message_listener(handler)
        self.mq.start()

    def stop(self):
        if self.mq:
            self.mq.stop()
            self.mq.join(timeout=5)
