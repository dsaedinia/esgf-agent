import gradio as gr
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from cmip_agent.agent import root_agent

APP_NAME = "cmip_agent"
session_service = InMemorySessionService()
runner = Runner(agent=root_agent, app_name=APP_NAME, session_service=session_service)


async def chat(message: str, history: list, session_state: dict) -> tuple[str, dict]:
    session_id = session_state.get("session_id")
    if session_id is None:
        session = await session_service.create_session(
            app_name=APP_NAME, user_id="demo_user"
        )
        session_id = session.id
        session_state = {"session_id": session_id}

    content = types.Content(role="user", parts=[types.Part(text=message)])
    reply_parts = []
    async for event in runner.run_async(
        user_id="demo_user", session_id=session_id, new_message=content
    ):
        if event.is_final_response() and event.content:
            for part in event.content.parts:
                if part.text:
                    reply_parts.append(part.text)

    return "".join(reply_parts), session_state


with gr.Blocks(title="ESGF/CMIP Agent") as demo:
    gr.Markdown("## 🌍 ESGF/CMIP Data Discovery Agent")
    gr.Markdown(
        "Ask about CMIP6/CMIP7 variables, and other facets, or request intake-esgf code to retrieve data."
    )
    session_state = gr.State({})
    chatbot = gr.Chatbot(height=800)
    msg = gr.Textbox(
        placeholder="e.g. Find CMIP6 variables for sea surface temperature",
        show_label=False,
        scale=6,
    )

    async def respond(message, history, state):
        reply, new_state = await chat(message, history, state)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})
        return "", history, new_state

    msg.submit(respond, [msg, chatbot, session_state], [msg, chatbot, session_state])

if __name__ == "__main__":
    demo.launch(theme=gr.themes.Soft())
