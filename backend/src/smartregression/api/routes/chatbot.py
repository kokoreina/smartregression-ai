"""Read-only public help; private chat reuses verified owner/project endpoints."""

from fastapi import APIRouter

from smartregression.ai_config import AiSettings
from smartregression.auth_config import web_environment
from smartregression.contracts.chatbot import ChatbotGuide
from smartregression.core.explorer.product_help import INTRODUCTION, LIMITATIONS, TOPICS


def chatbot_router():
    router = APIRouter(prefix="/api/v1/chatbot", tags=["chatbot"])

    @router.get("/guide", response_model=ChatbotGuide)
    def guide():
        return ChatbotGuide(
            introduction=INTRODUCTION,
            model=AiSettings.load(web_environment()).model,
            topics=TOPICS,
            limitations=LIMITATIONS,
        )

    return router
