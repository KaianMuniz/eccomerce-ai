from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.conversation import Conversation
from app.models.message import Message
from app.schemas.conversation import ConversationCreate, MessageCreate

DEFAULT_CONVERSATION_TITLE = "Nova conversa"


def create_conversation(session: Session, data: ConversationCreate) -> Conversation:
    conversation = Conversation(
        user_id=data.user_id,
        title=data.title or DEFAULT_CONVERSATION_TITLE,
    )
    session.add(conversation)
    session.commit()
    session.refresh(conversation)
    return conversation


def list_conversations(session: Session, user_id: str) -> list[Conversation]:
    statement = (
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc(), Conversation.id.desc())
    )
    return list(session.scalars(statement).all())


def get_conversation(
    session: Session,
    conversation_id: int,
    user_id: str,
) -> Conversation | None:
    statement = (
        select(Conversation)
        .options(selectinload(Conversation.messages))
        .where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    return session.scalar(statement)


def add_message(
    session: Session,
    conversation_id: int,
    user_id: str,
    data: MessageCreate,
) -> Message | None:
    conversation = session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conversation is None:
        return None

    message = Message(
        conversation_id=conversation.id,
        role=data.role,
        content=data.content,
    )
    conversation.updated_at = datetime.now(timezone.utc)
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def delete_conversation(
    session: Session,
    conversation_id: int,
    user_id: str,
) -> bool:
    conversation = session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conversation is None:
        return False

    session.delete(conversation)
    session.commit()
    return True
