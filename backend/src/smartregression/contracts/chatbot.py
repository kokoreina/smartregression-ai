"""Public product documentation, independent of private repository evidence."""

from typing import Literal

from smartregression.contracts.repository import WebValue


class HelpTopic(WebValue):
    id: str
    title: str
    text: str
    route: str


class ChatbotGuide(WebValue):
    schema_version: Literal["1.0.0"] = "1.0.0"
    introduction: str
    model: str
    topics: list[HelpTopic]
    limitations: list[str]
