"""Bounded acceptance for the authorized public EduMathVision project; no grants or retries."""

import argparse
import json
import time
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import text

from smartregression.composition import (
    account_service,
    personal_project_service,
    product_ai_service,
    product_project_chat_service,
    product_system_architecture_service,
)
from smartregression.contracts.project_chat import ChatConsentInput, ChatSend, ChatThreadInput
from smartregression.core.project_chat import build_context

QUESTION = (
    "Nếu thêm thanh toán để mở khóa tài khoản VIP và chỉ tài khoản VIP được chơi trò chơi "
    "thì dự án cần thay đổi như thế nào?"
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2] / "var/ux-chat-v2"
    root.mkdir(parents=True, exist_ok=True)
    result = {
        "scope": "authorized public repository; existing quota and model",
        "ai_requested": False,
    }
    with ExitStack() as stack:
        auth, _ = account_service(stack, required=True)
        projects = personal_project_service(auth)
        ai = product_ai_service(
            auth, SimpleNamespace(store=SimpleNamespace(report=lambda *_: None)), recover=False
        )
        architecture = product_system_architecture_service(auth, projects, ai)
        chat = product_project_chat_service(auth, architecture, projects, ai)
        with auth.store.engine.connect() as conn:
            row = conn.execute(
                text(
                    "SELECT p.id,p.owner_id FROM smartregression.web_projects p "
                    "JOIN smartregression.web_users u ON u.id=p.owner_id "
                    "WHERE p.id='d283e044-ae7b-4013-ab35-cd95056025aa' AND NOT p.deleted "
                    "AND NOT p.archived AND u.enabled AND u.verified "
                    "AND lower(p.repository_url)='https://github.com/nv-duymanh/mathvisionkid'"
                )
            ).first()
        if not row:
            raise SystemExit("No active authorized acceptance project; no state changed.")
        project, owner = map(str, row)
        state = chat.context(owner, project)
        if not state.ready:
            raise SystemExit("Saved project data is not ready; no provider request sent.")
        started = time.monotonic()
        doc, sources, signature = chat.knowledge(owner, project, state.commit)
        result["cold_knowledge_seconds"] = round(time.monotonic() - started, 3)
        started = time.monotonic()
        chat.knowledge(owner, project, state.commit)
        result["warm_knowledge_seconds"] = round(time.monotonic() - started, 3)
        started = time.monotonic()
        packet = build_context(state.commit, sources, doc, QUESTION, prechecked=True)
        result.update(
            commit=state.commit,
            partial=state.partial,
            files=len(sources),
            retrieval_seconds=round(time.monotonic() - started, 3),
            selected=[
                {"path": e.path, "line_start": e.line_start, "line_end": e.line_end}
                for e in packet.excerpts
            ],
            components=packet.context["components"],
        )
        if args.generate:
            preview = chat.preview(owner, project, state.commit)
            consent = (
                preview
                if preview.consent_id and preview.allow_source
                else chat.grant(
                    owner,
                    project,
                    ChatConsentInput(
                        commit=state.commit,
                        context_hash=preview.context_hash,
                        allow_metadata=True,
                        allow_source=True,
                    ),
                )
            )
            thread = chat.create_thread(
                owner,
                project,
                ChatThreadInput(
                    commit=state.commit, idempotency_key="ux-acceptance-" + signature[:40]
                ),
            )
            result["messages"] = []
            for index, question in enumerate(
                (
                    QUESTION,
                    "Dự án này làm gì và gồm những phần chính nào?",
                    "Phần quản lý VIP nên kiểm tra những trường hợp nào?",
                )
            ):
                message, execution = chat.send(
                    owner,
                    project,
                    str(thread.id),
                    ChatSend(
                        question="[Kiểm thử nghiệm thu] " + question,
                        consent_id=consent.consent_id,
                        idempotency_key="ux-live-" + signature[:32] + "-" + str(index),
                    ),
                )
                if execution:
                    result["ai_requested"] = True
                    chat.execute(*execution)
                saved = next(
                    m
                    for m in chat.store.messages(owner, project, str(thread.id))
                    if m.id == message.id
                )
                result["messages"].append(saved.model_dump(mode="json"))
                if saved.status != "completed":
                    break
        target = root / ("live-chat.json" if args.generate else "retrieval-final.json")
        target.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
