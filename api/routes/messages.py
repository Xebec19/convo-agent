from database import get_db
from db.models.conversation_model import Conversation
from db.models.message_model import Message
from db.models.user_model import User
from fastapi import APIRouter, Depends, HTTPException, status
from google_client.google_client import create_interaction
from logger import logger
from qdrant_client.models import (
    FieldCondition,
    Filter,
    MatchAny,
    MatchValue,
)
from schemas.messages import MessageRequest
from schemas.response import APIResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from vectordb.client import COLLECTION_NAME, qdrant_client

from api.middlewares.authentication import get_current_user

router = APIRouter(
    prefix="/messages", dependencies=[Depends(get_current_user)], tags=["messages"]
)


@router.post("/create", response_model=APIResponse)
async def create_message(
    request: MessageRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> APIResponse:

    if request.conversation_id == "" or request.conversation_id == None:
        logger.error("message creation failed! conversation ID missing.")
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid request")

    conversation = db.execute(
        select(Conversation)
        .where(Conversation.conversation_id == request.conversation_id)
        .where(Conversation.user_id == user.user_id)
    )

    if conversation is None:
        logger.error("message creation failed! conversation not found.")
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "bad request")

    message = Message(conversation_id=request.conversation_id, content=request.content)

    db.add(message)
    db.commit()

    history_rows = db.execute(
        select(Message)
        .where(Message.conversation_id == request.conversation_id)
        .order_by(Message.created_on.desc())
        .limit(15)
    )

    history_json = history_rows.scalars().all()

    history = [
        {"role": item.user_role, "content": item.content}
        for item in reversed(history_json)
    ]

    query = rewrite_query(history, request.content)

    # qdrant_client.

    return APIResponse(status=True, data="", message="message posted successfully")


async def rewrite_query(
    history: list[dict],
    user_message: str,
) -> str:

    prompt = f"""
    Given the conversation history, rewrite the latest
    user message into a standalone search query.

    Preserve the user's intent.
    Do not answer the question.
    Return only the rewritten query.

    Conversation:
    {history}

    Latest message:
    {user_message}
    """

    response = create_interaction(prompt)

    return response.strip()


# async def generate_answer(query: str, user_id: int, asset_ids: list[int]) -> str:

#     search_filter = Filter(
#         must=[
#             FieldCondition(key="user_id", match=MatchValue(value=str(user_id))),
#             FieldCondition(
#                 key="asset_id", match=MatchAny(any=[str(x) for x in asset_ids])
#             ),
#         ]
#     )

#     results = await qdrant_client.query_points(
#         collection_name=COLLECTION_NAME, query=search
#     )
