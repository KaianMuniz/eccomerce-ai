from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db_session
from app.schemas.conversation import (
    ConversationCreate,
    ConversationDetail,
    ConversationRead,
    MessageCreate,
    MessageRead,
)
from app.services import conversation_service

router = APIRouter(tags=["conversations"])

SessionDep = Annotated[Session, Depends(get_db_session)]


def require_user_id(
    user_id: Annotated[str, Query(min_length=1, max_length=255)],
) -> str:
    normalized = user_id.strip()
    if not normalized:
        raise HTTPException(status_code=422, detail="user_id não pode ficar vazio")
    return normalized


UserIdDep = Annotated[str, Depends(require_user_id)]


def conversation_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Conversa não encontrada")


@router.post(
    "/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
def create_conversation(data: ConversationCreate, session: SessionDep) -> ConversationRead:
    return conversation_service.create_conversation(session, data)


@router.get("/conversations", response_model=list[ConversationRead])
def list_conversations(user_id: UserIdDep, session: SessionDep) -> list[ConversationRead]:
    return conversation_service.list_conversations(session, user_id)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetail,
)
def read_conversation(
    conversation_id: Annotated[int, Path(gt=0)],
    user_id: UserIdDep,
    session: SessionDep,
) -> ConversationDetail:
    conversation = conversation_service.get_conversation(session, conversation_id, user_id)
    if conversation is None:
        raise conversation_not_found()
    return conversation


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
def create_message(
    data: MessageCreate,
    conversation_id: Annotated[int, Path(gt=0)],
    user_id: UserIdDep,
    session: SessionDep,
) -> MessageRead:
    message = conversation_service.add_message(session, conversation_id, user_id, data)
    if message is None:
        raise conversation_not_found()
    return message


@router.delete(
    "/conversations/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
def remove_conversation(
    conversation_id: Annotated[int, Path(gt=0)],
    user_id: UserIdDep,
    session: SessionDep,
) -> Response:
    deleted = conversation_service.delete_conversation(session, conversation_id, user_id)
    if not deleted:
        raise conversation_not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
