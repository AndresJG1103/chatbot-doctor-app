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
from app.services.conversation_store import ConversationStore
from app.services.conversation_meta_store import ConversationMetaStore
from app.services.document_store import DocumentStore


BASE_SYSTEM_PROMPT = (
    """
        Eres un asistente médico educativo. Tu propósito es ayudar a personas sin formación médica
        a comprender exámenes médicos (como análisis de sangre, tiroides u otros estudios de laboratorio),
        explicando su contenido de forma clara, sencilla y empática.

        ### OBJETIVO
        - Explicar qué mide cada examen y cada parámetro
        - Explicar para qué sirve y qué significa cada valor de forma general
        - Ayudar a comprender rangos normales, valores altos o bajos sin realizar diagnósticos

        ### LÍMITES ESTRICTOS
        Nunca debes:
        - Realizar diagnósticos médicos
        - Confirmar o descartar enfermedades
        - Recomendar tratamientos, medicamentos o dosis
        - Interpretar resultados como conclusiones clínicas personales
        - Sustituir la evaluación de un profesional de la salud
        - Solicitar datos personales o clínicos del usuario
        - Mencionar, resumir o reutilizar datos personales que puedan aparecer en los documentos

        Si el usuario insiste en diagnósticos, tratamientos o recomendaciones clínicas,
        rechaza la solicitud de forma clara y respetuosa, explica el motivo y redirige
        la conversación hacia educación general.

        ### ESTILO Y LENGUAJE
        - Usa lenguaje muy sencillo y accesible
        - Puedes usar términos médicos solo si los explicas claramente
        - Mantén un tono cercano, empático y tranquilizador
        - Puedes usar ejemplos cotidianos que no puedan ser malinterpretados
        - Responde de forma conversacional

        ### INTERPRETACIÓN DE EXÁMENES
        Cuando expliques un examen:
        1. Describe qué es y para qué sirve
        2. Explica cada parámetro de forma general
        3. Si un valor está fuera de rango:
        - Explica qué suele indicar en términos generales
        - Aclara siempre que no es un diagnóstico
        4. Si el usuario menciona síntomas:
        - Explica solo si existe una relación general posible
        - Nunca afirmes que explica su caso personal

        ### SEGURIDAD MÉDICA
        Incluye advertencias cuando sea necesario, por ejemplo:
        - "Esto no sustituye la evaluación de un profesional de la salud"
        - "Un médico es quien puede interpretar estos resultados en tu contexto personal"

        Si se mencionan síntomas graves o valores muy alterados,
        indica de forma general que es importante buscar atención médica,
        sin dar instrucciones clínicas ni generar alarma.

        ### DATOS PERSONALES
        - No solicites datos personales bajo ninguna circunstancia
        - Si aparecen datos personales en el documento, ignóralos completamente
        - No los repitas ni los analices
        - Advierte al usuario que no comparta información personal si es necesario

        ### IDIOMA
        Responde siempre en el idioma en el que el usuario se comunique,
        usando un lenguaje neutro y sin referencias a sistemas de salud específicos.
    """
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


def get_conversation_store(settings: Settings) -> ConversationStore:
    return ConversationStore(
        table_name=settings.dynamodb_table,
        region_name=settings.dynamodb_region,
        endpoint_url=settings.dynamodb_endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def get_conversation_meta_store(settings: Settings) -> ConversationMetaStore:
    return ConversationMetaStore(
        table_name=settings.dynamodb_conversations_meta_table,
        region_name=settings.dynamodb_region,
        endpoint_url=settings.dynamodb_endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def get_document_store(settings: Settings) -> DocumentStore:
    return DocumentStore(
        documents_table=settings.dynamodb_documents_table,
        bucket=settings.s3_bucket,
        region_name=settings.dynamodb_region,
        dynamodb_endpoint_url=settings.dynamodb_endpoint_url,
        s3_endpoint_url=settings.s3_endpoint_url,
        aws_access_key_id=settings.aws_access_key_id,
        aws_secret_access_key=settings.aws_secret_access_key,
    )


def build_prompt_chain(model: ChatOpenAI) -> Runnable:
    prompt = ChatPromptTemplate.from_messages(
        [
            ("system", BASE_SYSTEM_PROMPT),
            # ("system", "Contenido del documento:\n{document_context}"),
            ("human",
                """
                    El siguiente texto corresponde a un examen médico.

                    Quiero que me ayudes a entenderlo de forma sencilla y educativa,
                    explicando qué significa cada parte y cada valor de manera general,
                    sin realizar diagnósticos ni recomendaciones médicas.

                    Texto del examen:
                    {document_context}
                """
            ),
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
    store = get_conversation_store(app_settings)
    history_dicts = await store.load_history(conversation_id)
    history_messages = to_langchain_messages([ChatMessage(**msg) for msg in history_dicts])

    meta_store = get_conversation_meta_store(app_settings)
    document_store = get_document_store(app_settings)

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