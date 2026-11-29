from google import genai
from logger import logger

client = genai.Client()


def create_interaction(msg) -> str:
    interaction = client.interactions.create(model="gemini-2.5-flash", input=msg)

    response = interaction.output_text

    if response is None:
        logger.error(f"google client interaction failed for message: {msg}")
        return ""

    return response
