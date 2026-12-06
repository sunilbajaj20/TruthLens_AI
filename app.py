
import os
import re
import json

import requests
import streamlit as st
from dotenv import load_dotenv

# ---------------------------------------------------------
# 1. BASIC SETUP
# ---------------------------------------------------------

load_dotenv()

st.set_page_config(
    page_title="TruthLens AI",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="auto"
)

APP_TITLE = "TruthLens AI"
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

# ---------------------------------------------------------
# 2. API KEY SETTINGS
# ---------------------------------------------------------

def get_secret(name):
    """Read a secret from Streamlit secrets or environment."""
    try:
        value = st.secrets.get(name, "")
        if value:
            return value
    except Exception:
        pass

    return os.getenv(name, "")


GROQ_API_KEY = get_secret("GROQ_API_KEY")
GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
FACTCHECK_API_KEY = get_secret("FACTCHECK_API_KEY")


# ---------------------------------------------------------
# 3. PRIVACY: MASK PERSONAL INFORMATION
# ---------------------------------------------------------

def mask_personal_information(text):
    """
    Mask obvious email addresses, phone-like numbers
    and 12-digit ID-like numbers before external processing.

    This is only a basic privacy filter. It cannot detect
    every type of personal or identifying information.
    """

    text = re.sub(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',
        '[EMAIL MASKED]',
        text
    )

    # Mask 10-digit Indian mobile-like numbers.
    text = re.sub(
        r'(?<!\d)(?:\+91[\s-]?)?[6-9]\d{9}(?!\d)',
        '[PHONE MASKED]',
        text
    )

    # Mask 12-digit number patterns.
    text = re.sub(
        r'(?<!\d)\d{12}(?!\d)',
        '[12-DIGIT ID MASKED]',
        text
    )

    return text


# ---------------------------------------------------------
# 4. BASIC MESSAGE SAFETY CHECK
# ---------------------------------------------------------

HARMFUL_WORDS = [
    "idiot",
    "stupid",
    "loser",
    "ugly",
    "worthless",
    "shut up",
    "hate you",
    "kill yourself"
]

URGENT_PHRASES = [
    "i want to hurt myself",
    "i want to kill myself",
    "i am going to hurt myself",
    "someone is threatening to hurt me",
    "i am not safe"
]


def check_message_safety(text):
    """
    Limited keyword-based screening.
    It is not a complete cyberbullying or crisis detector.
    """

    lower_text = text.lower()

    urgent = any(
        phrase in lower_text for phrase in URGENT_PHRASES
    )

    harmful = [
        word for word in HARMFUL_WORDS
        if word in lower_text
    ]

    if urgent:
        return {
            "level": "urgent",
            "message": (
                "This message may describe an immediate safety concern. "
                "Please speak to a trusted adult, teacher or guardian now. "
                "If anyone is in immediate danger, contact local emergency help."
            ),
            "words": harmful
        }

    if harmful:
        return {
            "level": "review",
            "message": (
                "Some words in this message may hurt another person. "
                "Consider pausing and choosing kinder language."
            ),
            "words": harmful
        }

    return {
        "level": "clear",
        "message": (
            "No words from the limited keyword list were detected. "
            "That does not guarantee that the message is safe."
        ),
        "words": []
    }


# ---------------------------------------------------------
# 5. LLM: GROQ PRIMARY, GEMINI FALLBACK
# ---------------------------------------------------------

def ask_llm(prompt):
    """Use Groq first and Gemini if Groq is unavailable or fails."""

    groq_error = None

    if GROQ_API_KEY:
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": GROQ_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.3,
                    "max_tokens": 900
                },
                timeout=45
            )
            response.raise_for_status()
            data = response.json()
            answer = (
                data.get("choices", [{}])[0]
                .get("message", {}).get("content", "")
            )
            if answer and answer.strip():
                return answer.strip()
            groq_error = "Groq returned an empty response."
        except requests.exceptions.Timeout:
            groq_error = "Groq request timed out."
        except requests.exceptions.RequestException as exc:
            groq_error = f"Groq request failed: {exc}"
        except (ValueError, KeyError, IndexError, TypeError):
            groq_error = "Groq returned an unreadable response."
    else:
        groq_error = "GROQ_API_KEY is not configured."

    # Gemini fallback
    if GEMINI_API_KEY:
        try:
            response = requests.post(
                "https://generativelanguage.googleapis.com/"
                f"v1beta/models/{GEMINI_MODEL}:generateContent",
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": GEMINI_API_KEY
                },
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {
                        "temperature": 0.3,
                        "maxOutputTokens": 900
                    }
                },
                timeout=45
            )
            response.raise_for_status()
            data = response.json()
            candidates = data.get("candidates", [])
            parts = (
                candidates[0].get("content", {}).get("parts", [])
                if candidates else []
            )
            answer = "\n".join(
                part.get("text", "")
                for part in parts if part.get("text")
            )
            if answer.strip():
                return answer.strip()
            return "Neither AI provider returned a usable response."
        except requests.exceptions.Timeout:
            return "Both AI providers were unavailable: Gemini timed out."
        except requests.exceptions.RequestException:
            return (
                "Both AI providers are currently unavailable. "
                "Please check your API keys and internet connection."
            )
        except (ValueError, KeyError, IndexError, TypeError):
            return "Gemini returned an unreadable response."

    return (
        "AI is not configured. Add GROQ_API_KEY (primary) and "
        "GEMINI_API_KEY (fallback) to your environment or Streamlit secrets. "
        f"Groq status: {groq_error}"
    )


# ---------------------------------------------------------
# 6. GOOGLE FACT-CHECK SEARCH
# ---------------------------------------------------------

def search_fact_checks(query):
    """
    Searches published ClaimReview records using
    Google's Fact Check Tools API.
    """

    if not FACTCHECK_API_KEY:
        return None, (
            "Fact Check API is not configured. "
            "Ask your teacher to add FACTCHECK_API_KEY."
        )

    url = (
        "https://factchecktools.googleapis.com/"
        "v1alpha1/claims:search"
    )

    params = {
        "query": query,
        "languageCode": "en",
        "pageSize": 5,
        "key": FACTCHECK_API_KEY
    }

    try:
        response = requests.get(
            url,
            params=params,
            timeout=30
        )

        response.raise_for_status()
        data = response.json()

        claims = data.get("claims", [])

        return claims, None

    except requests.exceptions.RequestException:
        return None, (
            "Fact-check search failed. Check the API key, "
            "internet connection and API configuration."
        )

    except ValueError:
        return None, "The fact-check service returned unreadable data."


# ---------------------------------------------------------
# 7. EXTRACT PUBLISHED REVIEW INFORMATION
# ---------------------------------------------------------

def prepare_reviews(claims):
    reviews = []

    for claim in claims:
        for review in claim.get("claimReview", []):

            publisher = review.get("publisher", {})

            reviews.append({
                "claim": claim.get("text", "Not provided"),
                "claimant": claim.get("claimant", "Not provided"),
                "publisher": publisher.get(
                    "name", "Publisher not specified"
                ),
                "rating": review.get(
                    "textualRating", "Rating not specified"
                ),
                "title": review.get("title", "Review title not provided"),
                "date": review.get("reviewDate", "Date not provided"),
                "url": review.get("url", "")
            })

    return reviews


def render_page_heading(eyebrow, title, description, icon):
    """Consistent, responsive heading for each learning tool."""
    st.markdown(
        f"""
        <div class="tl-page-heading">
          <div class="tl-page-icon">{icon}</div>
          <div class="tl-page-copy">
            <div class="tl-section-kicker">{eyebrow}</div>
            <div class="tl-section-title">{title}</div>
            <div class="tl-section-copy">{description}</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True
    )


# ---------------------------------------------------------
# 8. CLAIM CHECKER
# ---------------------------------------------------------

def claim_checker():
    render_page_heading(
        "VERIFY BEFORE YOU SHARE",
        "Claim Checker",
        "Search published fact-check reviews and see what the original sources actually say.",
        "🔎"
    )

    claim = st.text_area(
        "Enter a claim",
        placeholder=(
            "Example: A message says that all schools "
            "will remain closed next Monday."
        ),
        max_chars=1000,
        key="claim_input"
    )

    st.caption(
        "Use fictional examples. Do not enter names, private chats, "
        "addresses, phone numbers or personal information."
    )

    if st.button("Check this claim", type="primary"):

        if len(claim.strip()) < 12:
            st.warning("Please enter a longer claim.")

        else:
            safe_claim = mask_personal_information(claim)

            with st.spinner("Searching published fact-check reviews..."):
                claims, error = search_fact_checks(safe_claim)

            if error:
                st.error(error)

            elif not claims:
                st.warning(
                    "No matching published fact-check review was found. "
                    "This does NOT mean that the claim is true."
                )

            else:
                reviews = prepare_reviews(claims)

                if not reviews:
                    st.info(
                        "Search results did not contain a usable review."
                    )

                else:
                    st.success(
                        f"Found {len(reviews)} published review record(s)."
                    )

                    for index, review in enumerate(reviews, start=1):
                        with st.expander(
                            f"Review {index}: {review['publisher']}"
                        ):
                            st.write("**Claim reviewed:**", review["claim"])
                            st.write("**Publisher:**", review["publisher"])
                            st.write("**Publisher rating:**", review["rating"])
                            st.write("**Review date:**", review["date"])
                            st.write("**Review title:**", review["title"])

                            if review["url"].startswith("https://"):
                                st.link_button(
                                    "Open original review",
                                    review["url"]
                                )

                    # The AI receives only the retrieved records,
                    # not permission to invent evidence.
                    prompt = f"""
You are TruthLens, a digital literacy educator
for school students.

Explain the following published fact-check records
in simple, neutral and age-appropriate language.

Student's claim:
{safe_claim}

Retrieved published records:
{json.dumps(reviews, ensure_ascii=False)}

Rules:
1. Use only the supplied records.
2. Never invent a publisher, rating, date, quotation or URL.
3. Explain that a publisher's rating belongs to that publisher.
4. Explain whether the reviewed claim is an exact match
   or only similar, if that can be determined.
5. If the records are not an exact match, say so.
6. Do not give an unsupported true or false verdict.
7. Mention what the student should check next.
8. Use short, simple paragraphs.
9. Do not shame anyone who shared the claim.
"""

                    with st.spinner("AI is explaining the evidence..."):
                        explanation = ask_llm(prompt)

                    st.markdown("### 🧠 AI explanation")
                    st.write(explanation)

                    st.info(
                        "Always open the original publisher's review. "
                        "Check its date, context and wording."
                    )


# ---------------------------------------------------------
# 9. KIND REPLY STUDIO
# ---------------------------------------------------------

def kind_reply_studio():
    render_page_heading(
        "COMMUNICATE WITH CARE",
        "Kind Reply Studio",
        "Turn heated or hurtful messages into respectful, constructive replies.",
        "💚"
    )

    message = st.text_area(
        "Enter a sample message",
        placeholder="Example: You are useless. You never do anything right.",
        max_chars=1000,
        key="kind_input"
    )

    tone = st.selectbox(
        "Choose the reply style",
        [
            "Friendly",
            "Calm and respectful",
            "Encouraging",
            "Polite but firm"
        ]
    )

    if st.button("Create a kind reply", type="primary"):

        if len(message.strip()) < 3:
            st.warning("Please enter a message.")

        else:
            safe_message = mask_personal_information(message)

            safety = check_message_safety(safe_message)

            if safety["level"] == "urgent":
                st.error(safety["message"])

            else:
                prompt = f"""
You are a kind digital communication coach
for students.

Rewrite the following message into a
{tone.lower()} response.

Original message:
{safe_message}

Rules:
1. Do not repeat insults or abusive words.
2. Do not threaten, shame or humiliate anyone.
3. Keep the meaning constructive.
4. Use simple language suitable for students.
5. If the original message contains bullying,
   do not normalise it.
6. If a person is being threatened or feels unsafe,
   encourage them to speak to a trusted adult.
7. Give one short rewritten message and one
   sentence explaining why it is kinder.
"""

                with st.spinner("Creating a respectful reply..."):
                    result = ask_llm(prompt)

                st.markdown("### Your kind reply")
                st.success(result)

                st.caption(
                    "AI suggestions should be reviewed by a person "
                    "before they are shared."
                )


# ---------------------------------------------------------
# 10. MESSAGE SAFETY CHECK
# ---------------------------------------------------------

def message_safety():
    render_page_heading(
        "PAUSE AND NOTICE",
        "Message Safety Scanner",
        "Check a fictional sample for a small set of potentially hurtful phrases. This is not a complete bullying detector.",
        "🛡️"
    )

    text = st.text_area(
        "Enter a fictional sample message",
        max_chars=1000,
        key="safety_input"
    )

    if st.button("Scan message"):

        if not text.strip():
            st.warning("Please enter a sample message.")

        else:
            safe_text = mask_personal_information(text)
            result = check_message_safety(safe_text)

            if result["level"] == "urgent":
                st.error("Possible urgent safety concern")
                st.write(result["message"])

            elif result["level"] == "review":
                st.warning("Please review this message")
                st.write(result["message"])

                st.write(
                    "**Detected words from the limited list:**",
                    ", ".join(result["words"])
                )

            else:
                st.success("No listed warning phrase was detected.")
                st.write(result["message"])

            st.caption(
                "This simple rule-based scanner can miss harmful messages "
                "and can flag harmless words. It does not diagnose emotions "
                "or determine a person's intentions."
            )


# ---------------------------------------------------------
# 11. DIGITAL WISDOM QUIZ
# ---------------------------------------------------------

QUIZ = [
    {
        "question": (
            "You receive a message saying that tomorrow is a school holiday. "
            "What should you do?"
        ),
        "options": [
            "Forward it immediately",
            "Check the official school communication",
            "Believe it because a friend sent it"
        ],
        "answer": "Check the official school communication",
        "explanation": (
            "Always verify important announcements through official sources."
        )
    },
    {
        "question": "Someone posts an insulting comment about you. What is best?",
        "options": [
            "Insult them back",
            "Share their personal details",
            "Do not retaliate; save evidence and tell a trusted adult"
        ],
        "answer": (
            "Do not retaliate; save evidence and tell a trusted adult"
        ),
        "explanation": (
            "Avoid escalation and seek help from a trusted adult."
        )
    },
    {
        "question": "A fact-check search finds no matching result. What does it mean?",
        "options": [
            "The claim is definitely true",
            "The claim is definitely false",
            "There is no matching review in those results"
        ],
        "answer": "There is no matching review in those results",
        "explanation": (
            "No result is not proof. Look for reliable sources and context."
        )
    },
    {
        "question": "What should you do before sharing a surprising message?",
        "options": [
            "Pause and check the source",
            "Share it quickly",
            "Change the headline to make it exciting"
        ],
        "answer": "Pause and check the source",
        "explanation": (
            "Check the source, date, evidence and context before sharing."
        )
    },
    {
        "question": "Should you paste someone's private chat into an AI tool?",
        "options": [
            "Yes, without asking",
            "Only if it is funny",
            "No, protect private information"
        ],
        "answer": "No, protect private information",
        "explanation": (
            "Do not share private messages or personal details without permission."
        )
    }
]


def digital_wisdom():
    render_page_heading(
        "LEARN BY PRACTISING",
        "Digital Wisdom Challenge",
        "Try these everyday online scenarios and practise making safer, kinder choices.",
        "🎓"
    )

    if "quiz_submitted" not in st.session_state:
        st.session_state.quiz_submitted = False

    answers = []

    with st.form("wisdom_quiz"):

        for i, question in enumerate(QUIZ):
            selected = st.radio(
                f"Q{i + 1}. {question['question']}",
                question["options"],
                key=f"quiz_{i}"
            )
            answers.append(selected)

        submitted = st.form_submit_button("Submit my answers")

    if submitted:
        score = 0

        for i, question in enumerate(QUIZ):
            if answers[i] == question["answer"]:
                score += 1

        st.session_state.quiz_submitted = True

        st.success(f"Your score: {score} / {len(QUIZ)}")

        for i, question in enumerate(QUIZ):
            if answers[i] == question["answer"]:
                st.write(f"✅ Question {i + 1}: Correct")
            else:
                st.write(
                    f"❌ Question {i + 1}: "
                    f"Correct answer: {question['answer']}"
                )

            st.caption(question["explanation"])

        if score == len(QUIZ):
            st.balloons()
            st.success("Excellent! You are a Digital Wisdom Champion.")


# ---------------------------------------------------------
# 12. MAIN APPLICATION INTERFACE
# ---------------------------------------------------------

# Custom visual system: responsive, student-friendly and touch-friendly.
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&family=Manrope:wght@500;600;700;800&display=swap');

:root {
    --tl-ink: #17233b;
    --tl-muted: #66738a;
    --tl-blue: #3156a5;
    --tl-blue-dark: #24458c;
    --tl-blue-soft: #edf3ff;
    --tl-mint: #e9f7f1;
    --tl-border: #e4eaf3;
    --tl-surface: #ffffff;
}
html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}
.stApp {
    background:
      radial-gradient(ellipse at 8% 0%, rgba(219,231,255,.55), transparent 34%),
      #f7f9fc;
    color: var(--tl-ink);
}
[data-testid="stHeader"] { background: transparent; }
[data-testid="stToolbar"] { right: 1rem; }
[data-testid="stMainBlockContainer"] {
    max-width: 1160px;
    padding-top: 1.35rem;
    padding-bottom: 3rem;
}
section[data-testid="stSidebar"] {
    display:block;
    background:linear-gradient(180deg,#f1f5fd 0%,#ffffff 100%);
    border-right:1px solid #e3eaf5;
}
section[data-testid="stSidebar"] > div {
    padding:1.35rem 1rem 1.5rem 1rem;
}
section[data-testid="stSidebar"] [data-testid="stMarkdown"] h2 {
    font-family:'Manrope',sans-serif;
    color:#17233b;
    font-size:1.2rem;
}
section[data-testid="stSidebar"] div[role="radiogroup"] {
    gap:7px;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    border:1px solid transparent;
    border-radius:12px;
    padding:9px 11px;
    background:rgba(255,255,255,.62);
    min-height:42px;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
    background:#e8efff;
    border-color:#cbd8f3;
    color:#24458c;
    font-weight:700;
}
#MainMenu, footer { visibility: hidden; }

.tl-brand-row {
    display:flex; align-items:center; gap:12px; margin-bottom:18px;
}
.tl-mark {
    width:46px; height:46px; border-radius:15px;
    display:flex; align-items:center; justify-content:center;
    color:white; font-size:23px; font-weight:800;
    background:linear-gradient(135deg,#4169bd,#253f83);
    box-shadow:0 8px 20px rgba(49,86,165,.22);
}
.tl-brand-name {
    font-family:'Manrope',sans-serif; font-size:19px;
    font-weight:800; letter-spacing:-.5px; color:var(--tl-ink);
}
.tl-brand-caption { color:var(--tl-muted); font-size:12px; margin-top:1px; }
.tl-hero {
    padding:30px 32px; border-radius:25px; color:white;
    background:linear-gradient(115deg,#203d7b 0%,#3159a9 62%,#5376c3 100%);
    box-shadow:0 16px 36px rgba(38,67,128,.16);
    margin: 8px 0 22px 0;
}
.tl-eyebrow {
    text-transform:uppercase; letter-spacing:1.7px;
    font-size:11px; font-weight:800; opacity:.78;
}
.tl-hero h1 {
    font-family:'Manrope',sans-serif; color:white;
    font-size:clamp(28px,4vw,43px); line-height:1.12;
    letter-spacing:-1.4px; margin:10px 0 9px 0;
}
.tl-hero p { color:rgba(255,255,255,.86); font-size:15px; margin:0; max-width:650px; }
.tl-pill-row { display:flex; flex-wrap:wrap; gap:8px; margin-top:19px; }
.tl-pill {
    border:1px solid rgba(255,255,255,.25); background:rgba(255,255,255,.12);
    color:white; padding:7px 11px; border-radius:999px; font-size:12px; font-weight:600;
}
.tl-section-kicker {
    color:var(--tl-blue); text-transform:uppercase; font-size:11px;
    letter-spacing:1.4px; font-weight:800; margin:4px 0 6px 0;
}
.tl-section-title {
    font-family:'Manrope',sans-serif; color:var(--tl-ink);
    font-size:25px; font-weight:800; letter-spacing:-.7px; margin:0 0 7px 0;
}
.tl-section-copy { color:var(--tl-muted); font-size:14px; margin-bottom:18px; }
.tl-feature {
    background:white; border:1px solid var(--tl-border); border-radius:18px;
    padding:21px; min-height:166px; height:calc(100% - 14px);
    margin-bottom:14px;
    box-shadow:0 5px 18px rgba(27,49,89,.035);
}
.tl-feature-icon {
    width:42px; height:42px; border-radius:13px; display:flex;
    align-items:center; justify-content:center; font-size:21px;
    background:var(--tl-blue-soft); margin-bottom:14px;
}
.tl-feature h3 { font-family:'Manrope',sans-serif; font-size:16px; margin:0 0 6px 0; color:var(--tl-ink); }
.tl-feature p { color:var(--tl-muted); font-size:13px; line-height:1.55; margin:0; }
.tl-step {
    background:#fff; border:1px solid var(--tl-border); border-radius:16px;
    padding:16px; height:100%;
}
.tl-step-num {
    width:28px; height:28px; display:flex; align-items:center; justify-content:center;
    border-radius:9px; background:#eaf0ff; color:var(--tl-blue);
    font-size:12px; font-weight:800; margin-bottom:10px;
}
.tl-step strong { display:block; font-size:14px; margin-bottom:4px; }
.tl-step span { color:var(--tl-muted); font-size:12px; line-height:1.45; }
.tl-footer {
    border-top:1px solid var(--tl-border); margin-top:30px; padding-top:17px;
    color:var(--tl-muted); font-size:12px;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] > label { display:none; }
section[data-testid="stSidebar"] div[data-testid="stRadio"] > div {
    display:flex; flex-wrap:wrap; gap:8px;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
    background:#fff; border:1px solid var(--tl-border); border-radius:999px;
    padding:8px 14px; margin:0; min-height:40px; transition:all .15s ease;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label:has(input:checked) {
    background:#eaf0ff; border-color:#9db4e9; color:#24458c; font-weight:700;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label > div:first-child {
    display:block;
}
div[data-testid="stTextArea"] textarea,
div[data-testid="stTextInput"] input,
div[data-testid="stSelectbox"] > div > div {
    border-radius:12px !important;
}
.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] button {
    border-radius:12px; min-height:44px; font-weight:700;
    padding: .55rem 1.1rem;
}
div[data-testid="stAlert"] { border-radius:14px; }
div[data-testid="stExpander"] {
    border:1px solid var(--tl-border); border-radius:14px; overflow:hidden;
}
div[data-testid="stMetric"] {
    background:#fff; border:1px solid var(--tl-border);
    padding:14px; border-radius:14px;
}
h1, h2, h3 { font-family:'Manrope',sans-serif; letter-spacing:-.5px; }
@media (max-width: 760px) {
    [data-testid="stMainBlockContainer"] {
        padding: .8rem .85rem 2rem .85rem;
    }
    .tl-brand-row { margin-bottom:12px; }
    .tl-mark { width:40px; height:40px; border-radius:13px; }
    .tl-hero { padding:23px 20px; border-radius:20px; margin:6px 0 18px 0; }
    .tl-hero h1 { font-size:30px; }
    .tl-hero p { font-size:14px; line-height:1.55; }
    .tl-section-title { font-size:22px; }
    .tl-feature { min-height:0; padding:17px; }
    .tl-step { padding:13px; }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] { gap:7px; }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        padding:7px 11px; min-height:40px; font-size:13px;
    }
    .stButton > button, div[data-testid="stFormSubmitButton"] button {
        width:100%; min-height:46px;
    }
    div[data-testid="stHorizontalBlock"] { gap: .65rem; }
}
@media (max-width: 430px) {
    .tl-hero h1 { font-size:27px; }
    .tl-pill { font-size:11px; }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        flex:1 1 calc(50% - 7px); justify-content:center; text-align:center;
    }
}

/* Refined page layout and mobile behaviour */
.tl-page-heading {
    display:flex; align-items:flex-start; gap:15px;
    padding:20px 22px; margin:2px 0 20px 0;
    background:linear-gradient(120deg,#ffffff 0%,#f2f6ff 100%);
    border:1px solid #e1e9f7; border-radius:20px;
    box-shadow:0 7px 22px rgba(35,58,103,.045);
}
.tl-page-icon {
    flex:0 0 48px; width:48px; height:48px;
    display:flex; align-items:center; justify-content:center;
    background:#e7efff; border-radius:15px; font-size:24px;
}
.tl-page-copy { min-width:0; }
.tl-page-copy .tl-section-kicker { margin-top:1px; }
.tl-page-copy .tl-section-title { margin-bottom:5px; }
.tl-page-copy .tl-section-copy { margin:0; line-height:1.55; }
.tl-feature {
    transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease;
}
.tl-feature:hover {
    transform:translateY(-2px);
    border-color:#cbd8f0;
    box-shadow:0 12px 26px rgba(27,49,89,.075);
}
.tl-step { box-shadow:0 4px 14px rgba(27,49,89,.025); }
div[data-testid="stTextArea"] textarea {
    font-size:16px !important; line-height:1.55 !important;
    min-height:125px; background:#fff !important;
    border:1px solid #dce4f0 !important;
}
div[data-testid="stTextArea"] textarea:focus {
    border-color:#7190d1 !important;
    box-shadow:0 0 0 3px rgba(65,105,189,.12) !important;
}
div[data-testid="stSelectbox"] > div > div {
    min-height:46px; background:#fff;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
    line-height:1.4; white-space:normal;
}
.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] button[kind="primary"] {
    background:linear-gradient(110deg,#3156a5,#426bc0);
    border:0; color:#fff;
    box-shadow:0 6px 15px rgba(49,86,165,.17);
}
.stButton > button[kind="primary"]:hover {
    background:linear-gradient(110deg,#24458c,#3156a5);
    border:0; color:#fff;
}
div[data-testid="stAlert"] { padding: .9rem 1rem; }
div[data-testid="stExpander"] details summary {
    font-weight:700; color:#20365f;
}
.tl-footer { line-height:1.7; }
@media (max-width: 760px) {
    [data-testid="stMainBlockContainer"] {
        padding: .65rem .8rem 1.8rem .8rem;
    }
    .tl-brand-row { gap:10px; }
    .tl-brand-name { font-size:18px; }
    .tl-hero { padding:22px 19px; }
    .tl-page-heading { padding:16px; gap:12px; border-radius:17px; }
    .tl-page-icon { flex-basis:42px; width:42px; height:42px; font-size:21px; }
    .tl-page-copy .tl-section-title { font-size:22px; }
    .tl-page-copy .tl-section-copy { font-size:13px; }
    /* Let feature and step cards flow naturally instead of squeezing. */
    div[data-testid="stHorizontalBlock"] {
        flex-wrap:wrap !important;
        gap:.7rem !important;
    }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
        flex:1 1 calc(50% - .7rem) !important;
        min-width:calc(50% - .7rem) !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] {
        display:flex; flex-wrap:wrap; gap:7px;
    }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        flex:1 1 calc(33.333% - 7px);
        justify-content:center; text-align:center;
        min-height:44px; padding:9px 8px;
        border-radius:13px;
    }
    div[data-testid="stTextArea"] textarea { min-height:115px; }
    .stButton > button, div[data-testid="stFormSubmitButton"] button {
        width:100%; min-height:48px;
    }
}
@media (max-width: 480px) {
    .tl-hero { padding:20px 17px; border-radius:18px; }
    .tl-hero h1 { font-size:27px; letter-spacing:-.8px; }
    .tl-pill-row { gap:6px; }
    .tl-pill { padding:6px 9px; font-size:10px; }
    .tl-page-heading { align-items:flex-start; padding:14px; }
    .tl-page-copy .tl-section-title { font-size:20px; }
    div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
        flex:1 1 100% !important;
        min-width:100% !important;
    }
    section[data-testid="stSidebar"] div[data-testid="stRadio"] > div[role="radiogroup"] > label {
        flex:1 1 calc(50% - 7px);
        font-size:12px; padding:8px 7px;
    }
    .tl-feature { padding:17px; }
    .tl-footer { font-size:11px; }
}


.tl-process {
    display:grid; grid-template-columns:repeat(4,minmax(0,1fr));
    gap:10px; margin:10px 0 4px 0;
}
.tl-process-item {
    display:flex; align-items:flex-start; gap:9px;
    padding:8px 4px; min-width:0;
}
.tl-process-number {
    flex:0 0 27px; width:27px; height:27px;
    display:flex; align-items:center; justify-content:center;
    border-radius:50%; background:#e8efff; color:#3156a5;
    font-size:11px; font-weight:800;
}
.tl-process-copy strong {
    display:block; color:#24334f; font-size:12px;
    letter-spacing:.35px; margin:1px 0 3px 0;
}
.tl-process-copy span {
    display:block; color:#718096; font-size:11px; line-height:1.4;
}
@media (max-width:760px) {
    .tl-feature { min-height:0; height:auto; margin-bottom:14px; }
    .tl-process { grid-template-columns:repeat(2,minmax(0,1fr)); gap:5px 12px; }
}
@media (max-width:480px) {
    .tl-process { grid-template-columns:1fr 1fr; gap:4px 8px; }
    .tl-process-item { padding:7px 0; gap:7px; }
    .tl-process-copy span { font-size:10px; }
}

</style>
""", unsafe_allow_html=True)

# Keep the TruthLens identity in the main page header, as in the earlier design.
st.markdown("""
<div class="tl-brand-row">
  <div class="tl-mark">T</div>
  <div>
    <div class="tl-brand-name">TruthLens <span style="color:#3156a5">AI</span></div>
    <div class="tl-brand-caption">Digital wisdom starts here</div>
  </div>
</div>
<div class="tl-hero">
  <div class="tl-eyebrow">DIGITAL WISDOM FOR EVERYDAY LIFE</div>
  <h1>Make every share<br> a thoughtful one.</h1>
  <p>Check what you see, understand the evidence and choose safer, kinder ways to communicate online.</p>
</div>
""", unsafe_allow_html=True)

# Familiar sidebar navigation; Streamlit automatically turns it into
# a drawer on narrow/mobile screens.
with st.sidebar:
    st.markdown("### Explore")
    page = st.radio(
        "Choose a learning tool",
        [
            "Home",
            "Claim Checker",
            "Kind Reply Studio",
            "Message Safety Scanner",
            "Digital Wisdom Quiz"
        ],
        label_visibility="collapsed",
        key="main_navigation"
    )
    st.divider()
    st.caption("Pause · Check · Think · Share Kindly")

st.markdown(
    '<div style="height:1px;background:#e4eaf3;margin:17px 0 24px 0;"></div>',
    unsafe_allow_html=True
)

if page == "Home":
    st.markdown('<div class="tl-section-kicker">Welcome to TruthLens</div>', unsafe_allow_html=True)
    st.markdown('<div class="tl-section-title">Your digital world, with a little more wisdom.</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="tl-section-copy">The internet helps us learn and connect. TruthLens helps you slow down, check what you see and choose how you respond.</div>',
        unsafe_allow_html=True
    )

    feature_data = [
        ("🔎", "Check before believing", "Search published fact-check reviews and explore what the evidence actually says."),
        ("🧠", "Understand the evidence", "Get a simple explanation of findings, gaps and what to check next."),
        ("💚", "Reply with kindness", "Turn hurtful or heated messages into respectful responses."),
        ("🛡️", "Stay safer online", "Practise spotting potentially harmful language and protecting private details.")
    ]
    for row_start in (0, 2):
        feature_cols = st.columns(2, gap="medium")
        for col, (icon, title, description) in zip(
            feature_cols, feature_data[row_start:row_start + 2]
        ):
            with col:
                st.markdown(
                    f'<div class="tl-feature"><div class="tl-feature-icon">{icon}</div>'
                    f'<h3>{title}</h3><p>{description}</p></div>',
                    unsafe_allow_html=True
                )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown('<div class="tl-section-kicker">A simple habit to remember</div>', unsafe_allow_html=True)
    st.markdown('<div class="tl-section-title">Pause. Check. Think. Share kindly.</div>', unsafe_allow_html=True)
    st.markdown(
        """
        <div class="tl-process">
          <div class="tl-process-item"><div class="tl-process-number">1</div><div class="tl-process-copy"><strong>PAUSE</strong><span>Don't forward immediately.</span></div></div>
          <div class="tl-process-item"><div class="tl-process-number">2</div><div class="tl-process-copy"><strong>CHECK</strong><span>Look for reliable sources.</span></div></div>
          <div class="tl-process-item"><div class="tl-process-number">3</div><div class="tl-process-copy"><strong>THINK</strong><span>Consider context and impact.</span></div></div>
          <div class="tl-process-item"><div class="tl-process-number">4</div><div class="tl-process-copy"><strong>SHARE KINDLY</strong><span>Be safe and respectful.</span></div></div>
        </div>
        """,
        unsafe_allow_html=True
    )

    st.info(
        "Privacy first: Use fictional examples. Avoid entering names, private chats, "
        "addresses, phone numbers, passwords or personal identification details."
    )

elif page == "Claim Checker":
    claim_checker()

elif page == "Kind Reply Studio":
    kind_reply_studio()

elif page == "Message Safety Scanner":
    message_safety()

elif page == "Digital Wisdom Quiz":
    digital_wisdom()

st.markdown(
    '<div class="tl-footer">TruthLens AI · Pause · Check · Think · Share Kindly<br>'
    'An educational tool, not an official fact-checking authority, counselling service or emergency service.</div>',
    unsafe_allow_html=True
)
