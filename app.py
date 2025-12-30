from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from agent.graph_agent import ask

st.set_page_config(page_title="TalentMatchAI", layout="centered")

st.title("TalentMatchAI (GraphRAG + Neo4j + Azure OpenAI)")

if "messages" not in st.session_state:
    st.session_state.messages = []

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])

q = st.chat_input("Zadaj pytanie (BI / staffing)...")
if q:
    st.session_state.messages.append({"role": "user", "content": q})
    with st.chat_message("user"):
        st.markdown(q)

    with st.chat_message("assistant"):
        ans = ask(q)
        st.markdown(ans)

    st.session_state.messages.append({"role": "assistant", "content": ans})
