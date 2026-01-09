import os
import time
import json
import streamlit as st
from openai import OpenAI  # <--- CHANGED LIBRARY

# --- PART 1: SECURE SETUP ---
def get_api_key() -> str | None:
    """Fetch the SambaNova API key from env or Streamlit secrets."""
    # Check for SAMBANOVA_API_KEY instead of GEMINI
    env_key = os.getenv("SAMBANOVA_API_KEY") 
    if env_key:
        return env_key
    try:
        return st.secrets.get("SAMBANOVA_API_KEY") 
    except Exception:
        return None

api_key = get_api_key()

# UI to input key if missing (Useful for testing)
if not api_key:
    with st.sidebar:
        api_key = st.text_input("Enter SambaNova API Key", type="password")
        if not api_key:
            st.warning("Please enter your SambaNova API Key to continue.")
            st.stop()

# INITIALIZE SAMBANOVA CLIENT
client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1",  # <--- SAMBANOVA ENDPOINT
)

# SET THE MODEL
MODEL_ID = "DeepSeek-R1-Distill-Llama-70B"

# Load local career data
@st.cache_data
def load_career_data():
    try:
        with open("career_data.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

CAREER_DATA = load_career_data()

def clean_thinking_tags(text: str) -> str:
    """Remove DeepSeek's thinking process tags from the response."""
    import re
    # Remove <think>...</think> tags and their content
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE)
    # Remove any standalone thinking markers
    text = re.sub(r'</?think>', '', text, flags=re.IGNORECASE)
    # Clean up extra whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

def generate_with_retry(system_prompt: str, user_prompt: str, max_retries: int = 3) -> str:
    """Generate content using SambaNova's DeepSeek model."""
    
    for attempt in range(max_retries):
        try:
            # CALL SAMBANOVA (OpenAI Compatible)
            response = client.chat.completions.create(
                model=MODEL_ID,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.6,  # Slightly lower for more factual career advice
                top_p=0.95
            )
            
            # Extract and clean the response
            raw_content = response.choices[0].message.content
            return clean_thinking_tags(raw_content)

        except Exception as e:
            error_msg = str(e)
            # Retry on rate limits or server errors
            if ("429" in error_msg or "500" in error_msg or "503" in error_msg) and attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 1s, 2s, 4s
                time.sleep(wait_time)
                continue
            
            # If it's a different error, return it nicely
            return f"Error communicating with AI: {e}"
    
    return "The AI service is currently busy. Please try again in a moment."

# --- PART 2: DEFINE THE BEHAVIOR ---
def get_local_data(career_keyword: str) -> dict:
    """Extract relevant local data for a career."""
    result = {}
    # Simple keyword matching from your JSON
    for key in CAREER_DATA.get("training_centers", {}):
        if key.lower() in career_keyword.lower() or career_keyword.lower() in key.lower():
            result["training"] = CAREER_DATA["training_centers"][key]
            result["salary"] = CAREER_DATA.get("salary_ranges", {}).get(key, "₹15,000-30,000/month")
            result["quick_actions"] = CAREER_DATA.get("quick_actions", {}).get(key, [])
            break
    result["scholarships"] = CAREER_DATA.get("scholarships", [])
    result["job_portals"] = CAREER_DATA.get("job_portals", [])
    return result

def build_system_instruction(user_lang: str, profile: dict) -> str:
    return f"""
You are 'PathFinder', an inspiring career counselor for rural Indian students. 
Respond in the language: {user_lang}.
User Details: Class {profile.get('class_grade')}, PIN {profile.get('pin')}.

Your Goal: Provide a clear, structured career path.

FORMAT YOUR RESPONSE EXACTLY LIKE THIS:

**Career Overview:**
- What it is (1 simple sentence)
- Estimated Salary: ₹[range] per month
- Why it's great: (1 motivational line)

**Your Path to Success:**

**Step 1: [Title]** (Duration: [time])
- Action: [specific action]
- Where: [Institute/Online]
- Approx Cost: ₹[amount]

**Step 2: [Title]** (Duration: [time])
- Action: [specific action]

**Step 3: [Title]** (Duration: [time])
- Action: [specific action]

**💡 Quick Wins:**
1. [Tiny action to start today]
2. [Free resource name]

**Scholarships:** [Name of 1 relevant scheme]
"""

def build_user_prompt(user_query: str, local_data: dict) -> str:
    # Inject local data into the prompt context
    data_context = ""
    if local_data.get("training"):
        training_list = "\n".join([f"- {t['name']} ({t['location']})" for t in local_data.get('training', [])])
        data_context = f"""
        Here is verified LOCAL DATA you must include in your answer if relevant:
        Training Centers nearby:
        {training_list}
        Local Salary Range: {local_data.get('salary')}
        """
    
    return f"""
    The student asks: "{user_query}"
    
    {data_context}
    
    Please provide the career guidance now using the LOCAL DATA above if it matches.
    """

# --- PART 3: UI & STATE ---
st.set_page_config(page_title="Rural Career Guide", page_icon="🌾")
st.title("🌾 Rural Career Guide")
st.caption(f"Powered by SambaNova: {MODEL_ID}")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "profile" not in st.session_state:
    st.session_state.profile = {
        "class_grade": "12",
        "interests": "",
        "pin": "",
        "language": "English",
    }

with st.sidebar:
    st.header("Student Details")
    with st.form("profile_form"):
        st.session_state.profile["class_grade"] = st.selectbox(
            "Class/Grade", ["8", "9", "10", "11", "12", "ITI", "Diploma", "Undergrad"], index=4
        )
        st.session_state.profile["interests"] = st.text_input("Interests", value=st.session_state.profile.get("interests", ""))
        st.session_state.profile["pin"] = st.text_input("PIN Code", value=st.session_state.profile.get("pin", ""))
        st.session_state.profile["language"] = st.selectbox("Language", ["English", "Hindi", "Hinglish", "Marathi", "Telugu", "Tamil"])
        
        submitted = st.form_submit_button("Save Profile")
        if submitted:
            st.success("Saved!")

# Display previous messages
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- PART 4: HANDLE USER INPUT ---
user_input = st.chat_input("Ex: How to become a Drone Pilot?")

if user_input:
    # 1. Display User Message
    st.chat_message("user").markdown(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})

    # 2. Prepare Data
    profile = st.session_state.profile
    
    # Get Local Data (Mock DB check)
    local_info = get_local_data(user_input)
    
    # Build Prompts
    sys_prompt = build_system_instruction(profile["language"], profile)
    usr_prompt = build_user_prompt(user_input, local_info)

    # 3. Generate Response
    with st.spinner("Analyzing path with DeepSeek-R1..."):
        response_text = generate_with_retry(sys_prompt, usr_prompt)

    # 4. Display AI Response
    with st.chat_message("assistant"):
        st.markdown(response_text)
    
    st.session_state.messages.append({"role": "assistant", "content": response_text})