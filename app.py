import re
import streamlit as st
from groq import Groq
from youtube_transcript_api import YouTubeTranscriptApi

MODEL = "openai/gpt-oss-20b"
MAX_CHARS = 15000  # keeps requests within the free plan's limits

st.set_page_config(page_title="YouTube Summarizer")
st.title("YouTube Video Summarizer")

with st.sidebar:
    st.header("Configuration")
    api_key = st.text_input("Enter your API key", type="password")
    st.caption("Get a free key at console.groq.com/keys")


def get_transcript(url):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([\w-]{11})", url)
    if not match:
        raise ValueError("That doesn't look like a YouTube link.")
    transcripts = YouTubeTranscriptApi().list(match.group(1))
    first = next(iter(transcripts))  # whichever language is available
    return " ".join(line.text for line in first.fetch())


def ask_groq(messages):
    response = Groq(api_key=api_key).chat.completions.create(
        model=MODEL,
        messages=messages,
        reasoning_effort="low",
        max_completion_tokens=2000,
    )
    return response.choices[0].message.content


url = st.text_input("YouTube link")
pasted = st.text_area("Or paste the transcript here")

if st.button("Summarize"):
    if not api_key:
        st.warning("Enter your API key in the sidebar first.")
    elif not url and not pasted.strip():
        st.warning("Add a YouTube link or paste a transcript.")
    else:
        for key in ("transcript", "summary", "chat"):
            st.session_state.pop(key, None)
        try:
            with st.spinner("Summarizing..."):
                text = pasted.strip() or get_transcript(url)
                if len(text) > MAX_CHARS:
                    st.info("Long video: only the first part was summarized.")
                    text = text[:MAX_CHARS]
                prompt = (
                    "Summarize this video transcript in simple English with these "
                    "headings: Summary, Overview, Key Points (bullets), Conclusion."
                    f"\n\nTranscript:\n{text}"
                )
                st.session_state.summary = ask_groq([{"role": "user", "content": prompt}])
                st.session_state.transcript = text
                st.session_state.chat = []
        except Exception as error:
            st.error(f"Something went wrong: {error}")

if "summary" in st.session_state:
    st.markdown(st.session_state.summary)
    st.divider()
    st.subheader("Ask about the video")

    for message in st.session_state.chat:
        st.chat_message(message["role"]).markdown(message["content"])

    question = st.chat_input("Type your question")
    if question:
        st.chat_message("user").markdown(question)
        system = (
            "Answer using only this video transcript. If the answer is not in it, "
            f"say so.\n\n{st.session_state.transcript}"
        )
        user_message = {"role": "user", "content": question}
        try:
            answer = ask_groq(
                [{"role": "system", "content": system}]
                + st.session_state.chat[-4:]
                + [user_message]
            )
            st.chat_message("assistant").markdown(answer)
            st.session_state.chat += [user_message, {"role": "assistant", "content": answer}]
        except Exception as error:
            st.error(f"Could not answer. Wait a minute and try again. ({error})")
