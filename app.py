import os
import time
import json
import streamlit as st
from google import genai


# --- PART 1: SECURE SETUP ---
def get_api_key() -> str | None:
    """Fetch the Gemini API key from env or Streamlit secrets without crashing if secrets are missing."""
    env_key = os.getenv("GEMINI_API_KEY")
    if env_key:
        return env_key
    try:
        return st.secrets.get("GEMINI_API_KEY")  # type: ignore[attr-defined]
    except Exception:
        return None


api_key = get_api_key()
if not api_key:
    st.error("Missing Gemini API key. Set GEMINI_API_KEY env var or st.secrets.")
    st.stop()

client = genai.Client(api_key=api_key)
# Models available for this API key (in priority order)
MODEL_ID = "gemini-flash-latest"
FALLBACK_MODELS = ["gemini-2.5-flash-lite", "gemini-flash-lite-latest", "gemini-2.5-flash-preview-09-2025", "gemini-2.5-flash-lite-preview-09-2025"]

# Load local career data
@st.cache_data
def load_career_data():
    try:
        with open("career_data.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

CAREER_DATA = load_career_data()


def generate_with_retry(prompt: str, max_retries: int = 3, use_search: bool = True) -> str:
    """Generate content with automatic retry, model fallback, and optional Google Search grounding."""
    models_to_try = [MODEL_ID] + FALLBACK_MODELS
    
    for model in models_to_try:
        for attempt in range(max_retries):
            try:
                # Try with Google Search grounding first
                if use_search:
                    try:
                        response = client.models.generate_content(
                            model=model,
                            contents=prompt,
                            config={
                                "tools": [{"google_search": {}}]
                            }
                        )
                        return response.text
                    except Exception as search_error:
                        # If search grounding fails, fall back to normal generation
                        if "not supported" in str(search_error).lower() or "invalid" in str(search_error).lower():
                            use_search = False  # Disable for remaining attempts
                        else:
                            raise search_error
                
                # Normal generation without search
                response = client.models.generate_content(
                    model=model,
                    contents=prompt
                )
                return response.text
            except Exception as e:
                error_msg = str(e)
                # Retry on overload (503) or rate limit (429)
                if ("503" in error_msg or "429" in error_msg or "UNAVAILABLE" in error_msg) and attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # 1s, 2s, 4s
                    time.sleep(wait_time)
                    continue
                # Try next model on last attempt or other errors
                break
    
    raise Exception("All models are currently unavailable. Please try again in a few minutes.")


# --- PART 2: DEFINE THE BEHAVIOR ---
def get_local_data(career_keyword: str) -> dict:
    """Extract relevant local data for a career."""
    result = {}
    for key in CAREER_DATA.get("training_centers", {}):
        if key.lower() in career_keyword.lower() or career_keyword.lower() in key.lower():
            result["training"] = CAREER_DATA["training_centers"][key]
            result["salary"] = CAREER_DATA.get("salary_ranges", {}).get(key, "₹15,000-30,000/month")
            result["quick_actions"] = CAREER_DATA.get("quick_actions", {}).get(key, [])
            break
    result["scholarships"] = CAREER_DATA.get("scholarships", [])
    result["job_portals"] = CAREER_DATA.get("job_portals", [])
    return result


def build_instruction(user_lang: str, profile: dict, user_query: str) -> str:
    # Try to extract career from query
    local_data = get_local_data(user_query)
    
    data_context = ""
    if local_data.get("training"):
        data_context = f"""
---LOCAL DATA (Use this real information)---
Salary Range: {local_data.get('salary', 'Not available')}

Training Centers:
{chr(10).join([f"- {t['name']}, {t['location']}, Cost: {t['cost']}, Duration: {t['duration']}" for t in local_data.get('training', [])])}

Quick Actions:
{chr(10).join([f"{i+1}. {a}" for i, a in enumerate(local_data.get('quick_actions', []))])}

Top Scholarships:
{chr(10).join([f"- {s['name']} ({s['for']}): {s['amount']}" for s in local_data.get('scholarships', [])[:3]])}

Job Search: {', '.join([p['name'] for p in local_data.get('job_portals', [])[:3]])}
---END LOCAL DATA---
"""
    
    return f"""
You are an inspiring career counselor for rural Indian students. Respond in {user_lang}.

{data_context}

**IMPORTANT: Use Google Search to find:**
- Latest salary trends and job openings for this career in India (2026)
- Current training program fees and availability
- Recent scholarship announcements and deadlines
- New government schemes or skill programs launched

Combine web search results with the LOCAL DATA provided above for the most accurate, up-to-date guidance.

FORMAT YOUR RESPONSE EXACTLY LIKE THIS:

**Career Overview:**
- What it is (1 simple sentence)
- Average Salary: ₹[range] per month/year
- Why it's great for you (1 motivational line)

**Your Path to Success:**

**Step 1: [Title]** (Timeline: [duration])
- Action: [specific, small action]
- Where: [ITI/polytechnic/online/local center name if known]
- Cost: ₹[amount] or Free

**Step 2: [Title]** (Timeline: [duration])
- Action: [specific, small action]
- Where: [specific place/program]
- Cost: ₹[amount] or Free

**Step 3: [Title]** (Timeline: [duration])
- Action: [specific, small action]
- Where: [specific place/program]
- Cost: ₹[amount] or Free

**💡 Quick Wins (Start Today):**
1. [One tiny action they can do right now]
2. [One free resource to check]
3. [One person to talk to]

**Scholarships & Support:** [List 1-2 relevant schemes briefly]

Keep each step small, clear, and achievable. Use positive, encouraging language. Ground to their class/grade, interests, and location (PIN: {profile.get('pin', 'N/A')}). Avoid long paragraphs.
User profile: {profile}
"""


# --- PART 3: UI & STATE ---
st.title("Rural Career Guide")
st.write("Ask how to start any career. Answers are concise and localized.")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "profile" not in st.session_state:
    st.session_state.profile = {
        "class_grade": None,
        "interests": "",
        "pin": "",
        "language": "English",
    }

with st.sidebar:
    st.header("Your details")
    with st.form("profile_form"):
        st.session_state.profile["class_grade"] = st.selectbox(
            "Class/Grade", ["", "8", "9", "10", "11", "12", "Undergrad", "Other"], index=0
        )
        st.session_state.profile["interests"] = st.text_input("Interests (e.g., driver, nurse, coder)", value=st.session_state.profile.get("interests", ""))
        st.session_state.profile["pin"] = st.text_input("PIN code (optional)", value=st.session_state.profile.get("pin", ""))
        st.session_state.profile["language"] = st.selectbox("Preferred language", ["English", "Hindi", "Marathi", "Tamil", "Telugu", "Kannada", "Bengali"])
        submitted = st.form_submit_button("Save profile")
    if submitted:
        st.success("Profile updated")
    
    st.divider()
    st.subheader("🌐 Real-time Search")
    use_web_search = st.checkbox("Enable live web search", value=True, help="Uses Google Search for latest job postings, salaries, and training info")
    if use_web_search:
        st.caption("✅ Will fetch real-time data")
    else:
        st.caption("📚 Using curated local data only")

profile = st.session_state.profile

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])


# --- PART 4: HANDLE USER INPUT ---
user_input = st.chat_input("Type your question here...")

if user_input:
    if not profile.get("class_grade") or not profile.get("interests"):
        st.warning("Please fill class/grade and interests in the sidebar first.")
    else:
        st.chat_message("user").markdown(user_input)
        st.session_state.messages.append({"role": "user", "content": user_input})

        try:
            system_instruction = build_instruction(profile["language"], profile, user_input)
            full_prompt = f"{system_instruction}\nUser question: {user_input}"

            with st.spinner("Searching the web and finding the best path for you..." if use_web_search else "Finding the best path for you..."):
                response_text = generate_with_retry(full_prompt, use_search=use_web_search)

            with st.chat_message("assistant"):
                st.markdown(response_text)

            st.session_state.messages.append({"role": "assistant", "content": response_text})

        except Exception as e:
            st.error(f"Error: {e}")