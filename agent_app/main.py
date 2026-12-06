import os
import hmac
import uuid
import logging
import json
import streamlit as st
from pathlib import Path
from agno.agent import Agent
from agno.models.vllm import VLLM
from agno.db.base import SessionType
from agno.db.json import JsonDb
from agno.tools.file import FileTools
from agno.tools.shell import ShellTools
from agno.tools.python import PythonTools
from agno.tools.sleep import SleepTools
from agno.tools.pandas import PandasTools
from agno.tools.calculator import CalculatorTools
from agno.tools.websearch import WebSearchTools

def display_result(result):
    """Safely display result as JSON if valid, otherwise as text."""
    try:
        parsed = json.loads(result)
        st.json(parsed)
    except (json.JSONDecodeError, ValueError):
        st.text(result)

st.title("Agent App")
st.set_page_config(layout="wide")

def require_token():
    """AGENT_TOKENを入力するまで、以降の処理を実行しない。"""
    expected = os.environ.get("AGENT_TOKEN", "")
    if not expected:
        st.error("AGENT_TOKENが未設定です。.envに設定して再起動してください。")
        st.stop()
    if st.session_state.get("authenticated"):
        return
    token = st.text_input("アクセストークン", type="password")
    if token and hmac.compare_digest(token.encode(), expected.encode()):
        st.session_state.authenticated = True
        st.rerun()
    if token:
        st.error("トークンが違います。")
    st.stop()

require_token()

if "db" not in st.session_state:
    st.session_state.db = JsonDb(db_path="/data")

def get_session_list():
    sessions = st.session_state.db.get_sessions(session_type=SessionType.AGENT, deserialize=False)
    if isinstance(sessions, tuple):
        sessions = sessions[0]
    return sessions

if "session_id" not in st.session_state:
    st.session_state.session_id = None

with st.sidebar:
    if st.button(":heavy_plus_sign: 新しいセッション"):
        st.session_state.session_id = None
        st.session_state.messages = []
        st.rerun()

    st.header(":material/chat: チャット一覧")
    
    sessions = get_session_list()
    
    for s in sessions:
        s_id = s.get("session_id")
        s_name = s.get("session_data", {}).get("session_name", s_id[:8])
        
        session_container = st.container(horizontal=True, horizontal_alignment="right", gap="small", vertical_alignment="center")
        col1, col2 = session_container.columns([6, 1], vertical_alignment="center", gap=None)
        
        if col1.button(f"{s_name}", key=f"session_{s_id}", type="tertiary", width="content"):
            st.session_state.session_id = s_id
            st.session_state.messages = []
            try:
                session = st.session_state.db.get_session(session_type=SessionType.AGENT, session_id=s_id)
                runs = session.runs
                
                st.session_state.has_session_name = bool(session.session_data.get("session_name") if session and session.session_data else None)
                
                if runs:
                    for run in runs:
                        for msg in run.messages:
                            if msg.role == "system":
                                continue
                            if msg.content:
                                message_dict = {
                                    "role": msg.role,
                                    "content": msg.content
                                }
                                if msg.role == "tool":
                                    message_dict["role"] = "assistant"
                                    message_dict["content"] = ""
                                    message_dict["tools"] = [{
                                        "name": getattr(msg, "tool_name", "Unknown Tool"),
                                        "args": getattr(msg, "tool_args", {}),
                                        "result": msg.content
                                    }]
                                st.session_state.messages.append(message_dict)
            except Exception as e:
                st.error(f"Error loading session history: {e}")
            st.rerun()
        
        if col2.button(":material/delete:", key=f"delete_{s_id}", type="tertiary", width="stretch"):
            try:
                st.session_state.db.delete_session(session_id=s_id)
                st.session_state.session_id = None
                st.session_state.messages = []
                st.success("Session deleted successfully!")
                st.rerun()
            except Exception as e:
                st.error(f"Error deleting session: {e}")

if "session_id" not in st.session_state:
    st.session_state.session_id = None
    st.session_state.messages = []

BASE_DIR = "/data/agent"
basedir = Path(BASE_DIR)
basedir.mkdir(parents=True, exist_ok=True)
st.session_state.agent = Agent(
    name="MirumeKun",
    session_id=st.session_state.session_id,
    model=VLLM(
        id="google/gemma-4-E4B-it",
        base_url="http://vllm:8000/v1",
        api_key="EMPTY"
    ),
    markdown=True,
    add_name_to_context=True,
    add_datetime_to_context=True,
    timezone_identifier="Asia/Tokyo",
    tools=[
        FileTools(base_dir=basedir),
        ShellTools(base_dir=basedir),
        PythonTools(base_dir=basedir),
        PandasTools(),
        SleepTools(),
        CalculatorTools(),
        WebSearchTools(region="jp-ja", timelimit="d")
    ],
    read_tool_call_history=True,
    system_message=f"必ず日本語で回答してください。何でもかんでもweb_searchするのやめてください。作業ディレクトリは{BASE_DIR}です。",
    db=st.session_state.db,
    add_history_to_context=True,
    num_history_runs=10,
    retries=3,
    delay_between_retries=2,
)

if st.session_state.session_id is None and st.session_state.agent.session_id is not None:
    st.session_state.session_id = st.session_state.agent.session_id

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if "tools" in message and message["tools"]:
            for tool_call in message["tools"]:
                with st.expander(f"🛠️ {tool_call['name']} {tool_call['args']}"):
                    display_result(tool_call["result"])
        st.markdown(message["content"])

if prompt := st.chat_input("What is up?"):
    if st.session_state.session_id is None:
        st.session_state.session_id = str(uuid.uuid4())
        st.session_state.agent.session_id = st.session_state.session_id
        st.session_state.has_session_name = False

    st.chat_message("user").markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    with st.chat_message("assistant"):
        tools_container = st.container()
        response_container = st.empty()
        
        
        logging.basicConfig(level=logging.INFO)
        logger = logging.getLogger(__name__)

        response_stream = st.session_state.agent.run(prompt, stream=True, stream_events=True)
        
        full_response = ""
        tool_calls = []
        
        placeholder = {}
        for event in response_stream:
            event_type = getattr(event, "event", None)
            logger.info(f"Stream Event type: {type(event)}, attr 'event': {event_type}")
            
            if event_type == "ToolCallStarted":
                tool = getattr(event, "tool", None)
                if tool:
                    call_id = getattr(tool, "tool_call_id", "N/A")
                    name = getattr(tool, "tool_name", "Unknown")
                    args = getattr(tool, "tool_args", {})
                    
                    tool_data = {"name": name, "args": args, "result": "Running..."}
                    with tools_container:
                        placeholder[call_id] = st.expander(f"🛠️ {name}: {args}", expanded=True)
                    logger.info(f"Tool Call Started: {name}")

            elif event_type == "ToolCallCompleted":
                tool = getattr(event, "tool", "")
                if tool:
                    call_id = getattr(tool, "tool_call_id", "N/A")
                    name = getattr(tool, "tool_name", "Unknown")
                    args = getattr(tool, "tool_args", {})
                    result = getattr(tool, "result", "")
                    
                    tool_data = {"name": name, "args": args, "result": result}
                    tool_calls.append(tool_data)
                    with tools_container:
                        if call_id in placeholder:
                            with placeholder[call_id]:
                                display_result(result)
                        else:
                            with st.expander(f"🛠️ {name}: {args}", expanded=True):
                                display_result(result)
                    logger.info(f"Tool Call Completed: {tool_data}")

            elif event_type == "RunContent":
                chunk_data = getattr(event, "event_data", None)
                if isinstance(chunk_data, str):
                    full_response += chunk_data
                    response_container.markdown(full_response)
                elif chunk_data and hasattr(chunk_data, "content") and chunk_data.content:
                    full_response += chunk_data.content
                    response_container.markdown(full_response)
                    
            elif event_type == "model_response_chunk":
                chunk_data = getattr(event, "event_data", None)
                if isinstance(chunk_data, str):
                    full_response += chunk_data
                    response_container.markdown(full_response)
                elif chunk_data and hasattr(chunk_data, "content") and chunk_data.content:
                    full_response += chunk_data.content
                    response_container.markdown(full_response)
            
            elif hasattr(event, "content") and event.content:
                try:
                    full_response += event.content
                except Exception as e:
                    full_response += str(event.content)
                response_container.markdown(full_response)
        
        if not st.session_state.get("has_session_name", False):
            st.session_state.agent.set_session_name(autogenerate=True)

    message_data = {"role": "assistant", "content": full_response}
    if tool_calls:
        message_data["tools"] = tool_calls
        
    st.session_state.messages.append(message_data)