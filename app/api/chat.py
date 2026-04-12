from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables import Runnable
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from app.config import Settings, get_settings
from app.services.factories import (
    create_conversation_meta_store,
    create_conversation_store,
    create_document_store,
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant", "system"]
    content: str


class ChatRequest(BaseModel):
    conversation_id: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)
    stream: bool = False


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str


router = APIRouter(prefix="/chat", tags=["chat"])


def get_model(settings: Settings) -> ChatOpenAI:
    return ChatOpenAI(
        api_key=settings.openai_api_key,
        model=settings.openai_model,
        temperature=settings.temperature,
    )


def build_prompt_chain(model: ChatOpenAI) -> Runnable:
    prompt = ChatPromptTemplate.from_messages(
        [
            ("human", "Contenido del documento:\n{document_context}"),
            MessagesPlaceholder(variable_name="history"),
            ("human", "{input}"),
        ]
    )
    return prompt | model


def to_langchain_messages(messages: list[ChatMessage]) -> list[BaseMessage]:
    lc_messages: list[BaseMessage] = []
    for msg in messages:
        if msg.role == "user":
            lc_messages.append(HumanMessage(content=msg.content))
        elif msg.role == "assistant":
            lc_messages.append(AIMessage(content=msg.content))
        else:
            lc_messages.append(SystemMessage(content=msg.content))
    return lc_messages


async def stream_response(
    chain: Runnable,
    history: list[BaseMessage],
    user_input: str,
    persist: callable,
    document_context: str,
) -> AsyncIterator[str]:
    collected: list[str] = []
    async for chunk in chain.astream(
        {"history": history, "input": user_input, "document_context": document_context}
    ):
        content = chunk.content or ""
        if content:
            collected.append(content)
            yield content

    await persist("".join(collected))


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    app_settings: Settings = Depends(get_settings),
) -> ChatResponse | StreamingResponse:
    if not app_settings.openai_api_key:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Falta configurar OPENAI_API_KEY",
        )

    if not payload.conversation_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Debes enviar conversation_id obtenido al subir el PDF",
        )

    conversation_id = payload.conversation_id
    store = create_conversation_store()
    history_dicts = await store.load_history(conversation_id)
    history_messages = to_langchain_messages([ChatMessage(**msg) for msg in history_dicts])

    meta_store = create_conversation_meta_store()
    document_store = create_document_store()

    document_id = await meta_store.get_document_id(conversation_id)
    if not document_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró documento asociado a la conversación",
        )

    document = await document_store.get_document(document_id)
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No se encontró el documento solicitado",
        )

    document_text = document.get("text", "").strip()

    user_input = payload.message.strip()
    if not user_input:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="El mensaje no puede estar vacío",
        )

    model = get_model(app_settings)
    chain = build_prompt_chain(model)

    async def persist(reply: str) -> None:
        await store.append_turn(conversation_id, user_input, reply)

    if payload.stream:
        return StreamingResponse(
            stream_response(
                chain,
                history_messages,
                user_input,
                persist,
                document_context=document_text,
            ),
            media_type="text/plain",
        )

    result = await chain.ainvoke(
        {"history": history_messages, "input": user_input, "document_context": document_text}
    )
    reply = result.content or ""
    await persist(reply)
    return ChatResponse(conversation_id=conversation_id, reply=reply)
