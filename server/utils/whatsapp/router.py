import base64
import re
from os import getenv
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import PlainTextResponse

from agno.agent.agent import Agent
from agno.media import Audio, File, Image, Video
from agno.team.team import Team
from agno.tools.whatsapp import WhatsAppTools
from agno.utils.log import log_error, log_info, log_warning
from agno.utils.whatsapp import get_media_async, send_image_message_async, typing_indicator_async, upload_media_async

from utils.db.engine import get_session
from utils.db.repositories.user_repository import UserRepository

from .security import validate_webhook_signature


def attach_routes(router: APIRouter, agent: Optional[Agent] = None, team: Optional[Team] = None) -> APIRouter:
    if agent is None and team is None:
        raise ValueError("Either agent or team must be provided.")

    whatsapp_tools = WhatsAppTools(async_mode=True)
    intro_name_message = (
        "Ola! \U0001F44B Eu sou o *FinanZap* \U0001F4B8. "
        "Antes de comecarmos, qual e o seu nome?"
    )

    def _extract_name_candidate(text: str) -> Optional[str]:
        cleaned = " ".join(text.strip().split())
        if not cleaned:
            return None

        # Prefixos comuns quando o usuario informa o proprio nome.
        patterns = (
            r"^meu nome e\s+(.+)$",
            r"^meu nome eh\s+(.+)$",
            r"^me chamo\s+(.+)$",
            r"^sou\s+(.+)$",
            r"^pode me chamar de\s+(.+)$",
            r"^chamo-me\s+(.+)$",
        )

        lowered = cleaned.lower()
        for pattern in patterns:
            match = re.match(pattern, lowered, flags=re.IGNORECASE)
            if match:
                start = match.start(1)
                candidate = cleaned[start:].strip(" .,!?:;")
                return _sanitize_name(candidate, prefixed=True)

        return _sanitize_name(cleaned, prefixed=False)

    def _sanitize_name(candidate: str, prefixed: bool) -> Optional[str]:
        value = " ".join(candidate.strip().split())
        if not value:
            return None
        if len(value) > 60:
            return None
        if any(char.isdigit() for char in value):
            return None

        blocked_terms = {
            "gastei",
            "paguei",
            "resumo",
            "hoje",
            "ontem",
            "mes",
            "categoria",
            "gasto",
            "lancamentos",
            "registro",
        }
        lowered = value.lower()
        if "r$" in lowered:
            return None
        tokens = {token.strip(".,!?;:") for token in lowered.split()}
        if tokens.intersection(blocked_terms):
            return None

        parts = value.split()
        max_parts = 4 if prefixed else 3
        if len(parts) > max_parts:
            return None
        if not prefixed and lowered in {"oi", "ola", "bom dia", "boa tarde", "boa noite", "tudo bem", "blz"}:
            return None
        if not prefixed and parts[0].lower() in {"oi", "ola", "opa", "eai"}:
            return None

        for part in parts:
            normalized = part.replace("-", "").replace("'", "")
            if len(normalized) < 2:
                return None
            if not normalized.isalpha():
                return None

        return value

    @router.get("/status")
    async def status():
        return {"status": "available"}

    @router.get("/webhook")
    async def verify_webhook(request: Request):
        mode = request.query_params.get("hub.mode")
        token = request.query_params.get("hub.verify_token")
        challenge = request.query_params.get("hub.challenge")

        verify_token = getenv("WHATSAPP_VERIFY_TOKEN")
        if not verify_token:
            raise HTTPException(status_code=500, detail="WHATSAPP_VERIFY_TOKEN is not set")

        if mode == "subscribe" and token == verify_token:
            if not challenge:
                raise HTTPException(status_code=400, detail="No challenge received")
            return PlainTextResponse(content=challenge)

        raise HTTPException(status_code=403, detail="Invalid verify token or mode")

    @router.post("/webhook")
    async def webhook(request: Request, background_tasks: BackgroundTasks):
        try:
            payload = await request.body()
            signature = request.headers.get("X-Hub-Signature-256")

            if not validate_webhook_signature(payload, signature):
                log_warning("Invalid webhook signature")
                raise HTTPException(status_code=403, detail="Invalid signature")

            body = await request.json()

            if body.get("object") != "whatsapp_business_account":
                log_warning(f"Received non-WhatsApp webhook object: {body.get('object')}")
                return {"status": "ignored"}

            for entry in body.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    messages = value.get("messages", [])
                    contacts = value.get("contacts", [])

                    for message in messages:
                        background_tasks.add_task(process_message, message, contacts, agent, team)

            return {"status": "processing"}

        except Exception as e:
            log_error(f"Error processing webhook: {str(e)}")
            raise HTTPException(status_code=500, detail=str(e))

    async def process_message(message: dict, contacts: list[dict], agent: Optional[Agent], team: Optional[Team]):
        log_info(message)
        phone_number = message.get("from")
        if not phone_number:
            log_warning("Incoming message without sender phone number")
            return

        try:
            message_image = None
            message_video = None
            message_audio = None
            message_doc = None
            source_type = "text"

            message_id = message.get("id")
            if message_id:
                await typing_indicator_async(message_id)

            message_type = message.get("type")
            if message_type == "text":
                message_text = message.get("text", {}).get("body", "")
            elif message_type == "image":
                source_type = "image"
                caption = message.get("image", {}).get("caption", "")
                message_text = f"{caption}\n\nImagem recebida. Extraia os dados do gasto se houver comprovante."
                message_image = message.get("image", {}).get("id")
            elif message_type == "video":
                source_type = "video"
                caption = message.get("video", {}).get("caption", "")
                message_text = f"{caption}\n\nVideo recebido. Extraia os dados do gasto se houver informacao relevante."
                message_video = message.get("video", {}).get("id")
            elif message_type == "audio":
                source_type = "audio"
                message_text = "Audio recebido. Transcreva e identifique se existe gasto para registrar."
                message_audio = message.get("audio", {}).get("id")
            elif message_type == "document":
                source_type = "document"
                message_text = "Documento recebido. Se for comprovante, extraia valor, descricao e categoria."
                message_doc = message.get("document", {}).get("id")
            elif message_type == "location":
                message_text = "Recebi sua localizacao, mas no momento registro apenas gastos por texto, audio, imagem ou documento."
            else:
                return

            session_factory = get_session()
            with session_factory() as session:
                users = UserRepository(session)
                user = users.get_or_create_by_phone(phone_number)
                user_name = (user.name or "").strip()

                if not user_name:
                    if message_type == "text":
                        candidate_name = _extract_name_candidate(message_text)
                        if candidate_name:
                            user.name = candidate_name
                            session.commit()
                            await _send_whatsapp_message(
                                phone_number,
                                (
                                    f"Prazer, *{candidate_name}*! \U00002728 "
                                    "Eu sou o *FinanZap* \U0001F4B8. Agora me conte seu gasto "
                                    "ou peca um resumo \U0001F60A"
                                ),
                            )
                        else:
                            session.commit()
                            await _send_whatsapp_message(phone_number, intro_name_message)
                        return

                    session.commit()
                    await _send_whatsapp_message(phone_number, intro_name_message)
                    return

            contact_name = None
            if contacts:
                contact_name = contacts[0].get("profile", {}).get("name")

            contextual_message = (
                f"[source_type={source_type}] [whatsapp_message_id={message_id}]"
                f"{f' [contact_name={contact_name}]' if contact_name else ''}\n{message_text}"
            )
            log_info(f"Processing message from {phone_number}: {contextual_message}")

            if agent:
                response = await agent.arun(
                    contextual_message,
                    user_id=phone_number,
                    session_id=f"wa:{phone_number}",
                    images=[Image(content=await get_media_async(message_image))] if message_image else None,
                    files=[File(content=await get_media_async(message_doc))] if message_doc else None,
                    videos=[Video(content=await get_media_async(message_video))] if message_video else None,
                    audio=[Audio(content=await get_media_async(message_audio))] if message_audio else None,
                )
            else:
                response = await team.arun(  # type: ignore
                    contextual_message,
                    user_id=phone_number,
                    session_id=f"wa:{phone_number}",
                    files=[File(content=await get_media_async(message_doc))] if message_doc else None,
                    images=[Image(content=await get_media_async(message_image))] if message_image else None,
                    videos=[Video(content=await get_media_async(message_video))] if message_video else None,
                    audio=[Audio(content=await get_media_async(message_audio))] if message_audio else None,
                )

            if response.images:
                number_of_images = len(response.images)
                log_info(f"images generated: {number_of_images}")
                for i in range(number_of_images):
                    image_content = response.images[i].content
                    image_bytes = None
                    if isinstance(image_content, bytes):
                        try:
                            decoded_string = image_content.decode("utf-8")
                            image_bytes = base64.b64decode(decoded_string)
                        except UnicodeDecodeError:
                            image_bytes = image_content
                    elif isinstance(image_content, str):
                        image_bytes = base64.b64decode(image_content)
                    else:
                        log_error(f"Unexpected image content type: {type(image_content)} for user {phone_number}")

                    if image_bytes:
                        media_id = await upload_media_async(
                            media_data=image_bytes,
                            mime_type="image/png",
                            filename="image.png",
                        )
                        await send_image_message_async(media_id=media_id, recipient=phone_number, text=response.content)
                    else:
                        log_warning(f"Could not process image for user {phone_number}. Type: {type(image_content)}")
                        await _send_whatsapp_message(phone_number, response.content)  # type: ignore
            else:
                await _send_whatsapp_message(phone_number, response.content)  # type: ignore

        except Exception as e:
            log_error(f"Error processing message: {str(e)}")
            try:
                await _send_whatsapp_message(
                    phone_number,
                    "Ops! \U0001F615 Nao consegui processar sua mensagem agora. Tente novamente em alguns segundos.",
                )
            except Exception as send_error:
                log_error(f"Error sending error message: {str(send_error)}")

    async def _send_whatsapp_message(recipient: str, message: str):
        if len(message) <= 4096:
            await whatsapp_tools.send_text_message_async(recipient=recipient, text=message)
            return

        message_batches = [message[i : i + 4000] for i in range(0, len(message), 4000)]

        for i, batch in enumerate(message_batches, 1):
            batch_message = f"[{i}/{len(message_batches)}] {batch}"
            await whatsapp_tools.send_text_message_async(recipient=recipient, text=batch_message)

    return router
