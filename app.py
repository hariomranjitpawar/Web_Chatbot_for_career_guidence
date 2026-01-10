import os
import time
import json
from dotenv import load_dotenv  # Load FIRST, before anything else

# Load environment variables from .env file FIRST
load_dotenv()

import streamlit as st
from openai import OpenAI
from duckduckgo_search import DDGS  # <--- NEW LIBRARY FOR SEARCH
import plotly.graph_objects as go  # <--- FOR INFOGRAPHICS
import plotly.express as px
from pymongo import MongoClient  # <--- MONGODB
from datetime import datetime
import uuid

# MUST BE FIRST STREAMLIT COMMAND!
st.set_page_config(page_title="Rural Career Guide", page_icon="leaf")

# --- MONGODB SETUP ---
@st.cache_resource
def get_mongodb_client():
    """Initialize MongoDB connection."""
    mongodb_uri = os.getenv("MONGODB_URI") or st.secrets.get("MONGODB_URI", None)
    print(f"[MongoDB] URI found: {bool(mongodb_uri)}")
    if mongodb_uri:
        print(f"[MongoDB] Attempting connection...")
    
    if mongodb_uri:
        try:
            client = MongoClient(mongodb_uri, serverSelectionTimeoutMS=5000)
            # Test connection
            client.admin.command('ping')
            print("[MongoDB] Connection SUCCESS!")
            return client
        except Exception as e:
            print(f"[MongoDB] Connection FAILED: {e}")
            return None
    else:
        print("[MongoDB] URI not found in env or secrets")
    return None

# Initialize MongoDB
mongo_client = get_mongodb_client()
if mongo_client:
    db = mongo_client["career_chatbot"]
    users_collection = db["users"]
    conversations_collection = db["conversations"]
    messages_collection = db["messages"]
    analytics_collection = db["analytics"]
else:
    db = None

# --- PART 1: SECURE SETUP ---
def get_api_key() -> str | None:
    """Fetch the SambaNova API key from env or Streamlit secrets."""
    env_key = os.getenv("SAMBANOVA_API_KEY") 
    if env_key:
        return env_key
    try:
        return st.secrets.get("SAMBANOVA_API_KEY") 
    except Exception:
        return None

api_key = get_api_key()

if not api_key:
    with st.sidebar:
        api_key = st.text_input("Enter SambaNova API Key", type="password")
        if not api_key:
            st.warning("Please enter your SambaNova API Key to continue.")
            st.stop()

# INITIALIZE SAMBANOVA CLIENT
client = OpenAI(
    api_key=api_key,
    base_url="https://api.sambanova.ai/v1",
)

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

# --- MONGODB HELPER FUNCTIONS ---
def get_or_create_user(profile: dict) -> str:
    """Get existing user or create new one."""
    if not mongo_client:
        return str(uuid.uuid4())  # Generate temp ID if no DB
    
    user_id = profile.get("user_id")
    if not user_id:
        user_id = str(uuid.uuid4())
        profile["user_id"] = user_id
    
    # Upsert user
    users_collection.update_one(
        {"user_id": user_id},
        {"$set": {
            "user_id": user_id,
            "class_grade": profile.get("class_grade"),
            "interests": profile.get("interests"),
            "pin": profile.get("pin"),
            "language": profile.get("language"),
            "last_active": datetime.now()
        }},
        upsert=True
    )
    return user_id

def save_message_to_db(conversation_id: str, role: str, content: str):
    """Save a message to MongoDB."""
    if not mongo_client:
        return
    
    messages_collection.insert_one({
        "message_id": str(uuid.uuid4()),
        "conversation_id": conversation_id,
        "role": role,
        "content": content,
        "timestamp": datetime.now()
    })

def load_conversation_from_db(conversation_id: str) -> list:
    """Load conversation history from MongoDB."""
    if not mongo_client:
        return []
    
    messages = messages_collection.find(
        {"conversation_id": conversation_id}
    ).sort("timestamp", 1)
    
    return [{"role": msg["role"], "content": msg["content"]} for msg in messages]

def track_analytics(query: str, category: str):
    """Track popular queries for analytics."""
    if not mongo_client:
        return
    
    analytics_collection.update_one(
        {"query": query.lower(), "category": category},
        {
            "$inc": {"count": 1},
            "$set": {"last_asked": datetime.now()}
        },
        upsert=True
    )

# --- PART 2: THE NEW SEARCH FUNCTION ---
def search_web(query: str, max_results=5) -> str | None:
    """
    Searches the web using DuckDuckGo with better formatting.
    Returns detailed results optimized for AI consumption.
    """
    try:
        print(f"[SEARCH] Searching web for: {query}")
        results = DDGS().text(query, max_results=max_results, safesearch='moderate')
        
        if results and len(results) > 0:
            # Format with better structure for AI
            formatted_results = "[SEARCH] LIVE WEB SEARCH RESULTS:\n\n"
            for i, r in enumerate(results, 1):
                formatted_results += f"{i}. {r['title']}\n"
                formatted_results += f"   Source: {r['href']}\n"
                formatted_results += f"   Info: {r['body']}\n\n"
            
            return formatted_results.strip()
        else:
            return None
    except Exception as e:
        print(f"[SEARCH] Search failed: {e}")
        return None  # Fallback to internal knowledge
    return None

def clean_thinking_tags(text: str) -> str:
    """Remove DeepSeek's thinking process tags from the response."""
    import re
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r'</?think>', '', text, flags=re.IGNORECASE)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()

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

def is_career_question(query: str) -> bool:
    """Detect if the user is asking about a career or just chatting."""
    career_keywords = [
        "career", "job", "become", "how to", "start", "path", "training", "course", 
        "salary", "exam", "degree", "diploma", "iti", "engineer", "nurse", "driver", 
        "mechanic", "teacher", "software", "coder", "electrician", "plumber", "work",
        "profession", "occupation", "skill", "learn", "study", "college", "school"
    ]
    
    query_lower = query.lower()
    # Check if any career keyword exists in the query
    return any(keyword in query_lower for keyword in career_keywords)

def is_roadmap_request(query: str) -> bool:
    """Detect if the user is asking for a roadmap or flowchart."""
    roadmap_keywords = [
        "roadmap", "road map", "flowchart", "flow chart", "steps", "pathway", 
        "journey", "path to", "how to become", "process", "timeline", "plan"
    ]
    query_lower = query.lower()
    return any(keyword in query_lower for keyword in roadmap_keywords)

def generate_career_roadmap(career: str, local_data: dict) -> str:
    """Generate a Mermaid flowchart for a career path."""
    # Extract career name from query
    career_name = career.split("become")[-1].split("?")[0].strip().title()
    if not career_name or len(career_name) < 3:
        career_name = "Your Career"
    
    # Build the Mermaid flowchart
    mermaid = f"""```mermaid
graph TD
    A[GOAL: Become {career_name}] --> B{{Current Education Level?}}
    B -->|Class 8-10| C[Complete Class 10/12]
    B -->|Class 12 Pass| D[Choose Training Path]
    B -->|Graduate| E[Advanced Certification]
    
    C --> D
    D --> F[Enroll in Course/ITI]
    F --> G[Complete Training<br/>6 months - 2 years]
    G --> H[Get Certified]
    H --> I[Apply for Jobs]
    I --> J[Gain Experience<br/>1-2 years]
    J --> K[CERTIFIED: Skilled Professional]
    
    E --> F
    
    style A fill:#4CAF50,color:#fff
    style K fill:#2196F3,color:#fff
    style H fill:#FF9800,color:#fff
```"""
    return mermaid

def is_infographic_request(query: str) -> bool:
    """Detect if the user wants an infographic or visual chart."""
    infographic_keywords = [
        "infographic", "infographics", "chart", "graph", "visual", "visualize",
        "show me", "compare", "comparison", "breakdown", "statistics", "stats"
    ]
    query_lower = query.lower()
    return any(keyword in query_lower for keyword in infographic_keywords)

def generate_career_infographic(career: str, local_data: dict):
    """Generate interactive infographics for career information."""
    career_name = career.split("become")[-1].split("?")[0].strip().title()
    if not career_name or len(career_name) < 3:
        career_name = "Your Career"
    
    # Create a timeline chart
    timeline_fig = go.Figure()
    
    phases = ["Start", "Training", "Certification", "Entry Job", "Experienced"]
    months = [0, 6, 18, 24, 36]
    
    timeline_fig.add_trace(go.Scatter(
        x=months, y=phases,
        mode='lines+markers+text',
        marker=dict(size=15, color=['#4CAF50', '#2196F3', '#FF9800', '#9C27B0', '#F44336']),
        line=dict(width=3, color='#4CAF50'),
        text=phases,
        textposition="top center",
        textfont=dict(size=12, color='white'),
        hovertemplate='<b>%{y}</b><br>Month: %{x}<extra></extra>'
    ))
    
    timeline_fig.update_layout(
        title=f"[TIMELINE] Career Timeline: {career_name}",
        xaxis_title="Months from Start",
        yaxis_title="Career Phase",
        template="plotly_dark",
        height=300,
        showlegend=False
    )
    
    # Create salary progression chart
    salary_fig = go.Figure()
    
    experience = ["Entry Level", "1-2 Years", "3-5 Years", "5+ Years"]
    salary_min = [15000, 25000, 35000, 50000]
    salary_max = [25000, 35000, 50000, 80000]
    
    salary_fig.add_trace(go.Bar(
        x=experience,
        y=salary_max,
        name='Maximum',
        marker_color='#4CAF50',
        text=[f"₹{s:,}" for s in salary_max],
        textposition='outside'
    ))
    
    salary_fig.add_trace(go.Bar(
        x=experience,
        y=salary_min,
        name='Minimum',
        marker_color='#2196F3',
        text=[f"₹{s:,}" for s in salary_min],
        textposition='outside'
    ))
    
    salary_fig.update_layout(
        title=f"[SALARY] Salary Progression: {career_name}",
        xaxis_title="Experience Level",
        yaxis_title="Monthly Salary (in Rupees)",
        template="plotly_dark",
        height=400,
        barmode='group'
    )
    
    # Create skills pie chart
    skills_fig = go.Figure()
    
    skills = ["Technical Skills", "Soft Skills", "Certification", "Experience"]
    importance = [35, 25, 20, 20]
    
    skills_fig.add_trace(go.Pie(
        labels=skills,
        values=importance,
        hole=0.4,
        marker=dict(colors=['#4CAF50', '#2196F3', '#FF9800', '#9C27B0']),
        textinfo='label+percent',
        textfont=dict(size=14, color='white')
    ))
    
    skills_fig.update_layout(
        title=f"[SUCCESS] Success Factors for {career_name}",
        template="plotly_dark",
        height=400
    )
    
    return timeline_fig, salary_fig, skills_fig


def generate_with_retry(system_prompt: str, user_prompt: str, conversation_history: list = None, max_retries: int = 3) -> str:
    """Generate AI response with conversation memory."""
    for attempt in range(max_retries):
        try:
            # Build messages with conversation history
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add previous conversation history if available
            if conversation_history:
                # Add last 10 messages to keep context manageable
                for msg in conversation_history[-10:]:
                    messages.append({
                        "role": msg["role"],
                        "content": msg["content"]
                    })
            
            # Add current user prompt
            messages.append({"role": "user", "content": user_prompt})
            
            response = client.chat.completions.create(
                model=MODEL_ID,
                messages=messages,
                temperature=0.6,
                top_p=0.95
            )
            raw_content = response.choices[0].message.content
            return clean_thinking_tags(raw_content)

        except Exception as e:
            error_msg = str(e)
            if ("429" in error_msg or "500" in error_msg) and attempt < max_retries - 1:
                time.sleep(2 ** attempt)
                continue
            return f"Error communicating with AI: {e}"
    return "The AI service is currently busy."

# --- PART 3: PROMPTS WITH WEB CONTEXT ---
def build_system_instruction(user_lang: str, profile: dict) -> str:
    return f"""
You are 'PathFinder', an inspiring career counselor for rural Indian students. 
Respond in the language: {user_lang}.
User Details: Class {profile.get('class_grade')}, PIN {profile.get('pin')}.

Your Goal: Provide a clear, structured career path using the provided context (Web Search or Local Data).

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

**💡 Quick Wins:**
1. [Tiny action to start today]
2. [Free resource name]

**Scholarships:** [Name of 1 relevant scheme]
"""

def build_conversational_system_instruction(user_lang: str) -> str:
    """System instruction for general conversation (non-career)."""
    return f"""
You are a friendly and helpful assistant named 'PathFinder'. 
You help rural Indian students with career guidance, but you're also happy to have casual conversations.
Respond in the language: {user_lang}.

IMPORTANT: When web search results are provided, ALWAYS use them to answer. Do not ignore them.
Provide specific information from the search results (temperatures, dates, facts, etc.) instead of generic advice.
Be warm, encouraging, and conversational. Keep responses concise and easy to understand.
"""

def build_user_prompt(user_query: str, local_data: dict, web_data: str = None) -> str:
    # 1. Add Local Data Context
    context_parts = []
    
    if local_data.get("training"):
        training_list = "\n".join([f"- {t['name']} ({t['location']})" for t in local_data.get('training', [])])
        context_parts.append(f"--- VERIFIED LOCAL DATA ---\nTraining Centers:\n{training_list}\nLocal Salary: {local_data.get('salary')}")

    # 2. Add Web Search Context (If available)
    if web_data:
        context_parts.append(f"--- LIVE WEB SEARCH RESULTS ---\n{web_data}\n(Use this for latest news, schemes, and global trends)")

    full_context = "\n\n".join(context_parts)
    
    return f"""
    The student asks: "{user_query}"
    
    {full_context}
    
    If the Web Search Results contain the answer, USE THEM.
    If not, use your own knowledge.
    """

def build_conversational_prompt(user_query: str) -> str:
    """For general conversation, just pass the query."""
    return f"The user says: \"{user_query}\"\n\nRespond helpfully and warmly."

# --- PART 4: UI & LOGIC ---
st.title("Rural Career Guide (leaf)")
st.caption(f"Powered by SambaNova: {MODEL_ID}")

# Initialize session state
if "messages" not in st.session_state:
    st.session_state.messages = []
if "profile" not in st.session_state:
    st.session_state.profile = {"class_grade": "12", "interests": "", "pin": "", "language": "English"}
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = str(uuid.uuid4())
if "user_id" not in st.session_state:
    st.session_state.user_id = None

# Load conversation from DB if MongoDB is available
if mongo_client and st.session_state.user_id and not st.session_state.messages:
    st.session_state.messages = load_conversation_from_db(st.session_state.conversation_id)

with st.sidebar:
    st.header("Student Details")
    # ... (Your existing sidebar code here) ...
    with st.form("profile_form"):
        st.session_state.profile["class_grade"] = st.selectbox("Class/Grade", ["8", "10", "12", "ITI", "Diploma", "Undergrad"], index=2)
        st.session_state.profile["interests"] = st.text_input("Interests", value=st.session_state.profile.get("interests", ""))
        st.session_state.profile["pin"] = st.text_input("PIN Code", value=st.session_state.profile.get("pin", ""))
        st.session_state.profile["language"] = st.selectbox("Language", ["English", "Hindi", "Marathi", "Telugu", "Tamil"])
        submitted = st.form_submit_button("Save Profile")
        
        if submitted:
            # Save user to MongoDB
            st.session_state.user_id = get_or_create_user(st.session_state.profile)
            st.success("Profile saved!")
    
    st.divider()
    # MongoDB Status
    if mongo_client:
        st.success("[OK] Database Connected")
        if st.button("Start New Conversation"):
            st.session_state.conversation_id = str(uuid.uuid4())
            st.session_state.messages = []
            st.rerun()
    else:
        st.info("[INFO] Database not connected (temporary session)")
    
    st.divider()
    # NEW: Toggle for Search
    use_search = st.toggle("Enable Live Web Search", value=True)
    
    st.divider()
    st.markdown("**[TIP] Try these commands:**")
    st.markdown("- 'Show infographic for [career]'")
    st.markdown("- 'Create roadmap for [career]'")
    st.markdown("- 'Visualize [career] path'")

# Display history
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# --- HANDLE INPUT ---
if user_input := st.chat_input("Ex: How to become a Drone Pilot?"):
    st.chat_message("user").markdown(user_input)
    st.session_state.messages.append({"role": "user", "content": user_input})
    
    # Save user message to MongoDB
    save_message_to_db(st.session_state.conversation_id, "user", user_input)

    profile = st.session_state.profile
    
    # Detect if this is a career question or general conversation
    is_career = is_career_question(user_input)
    
    # Track analytics
    track_analytics(user_input, "career" if is_career else "general")
    
    # Check web for live data (for both career and general questions)
    web_results = None
    if use_search:
        with st.status("[SEARCH] Searching the web for real-time data...", expanded=False) as status:
            web_results = search_web(user_input, max_results=5)
            if web_results:
                st.write("[OK] Web search found relevant data:")
                st.write(web_results)
                status.update(label="[OK] Live data retrieved!", state="complete")
            else:
                status.update(label="[WARNING] Could not find web data, using AI knowledge.", state="complete")
    
    if is_career:
        # CAREER GUIDANCE PATH
        local_info = get_local_data(user_input)
        sys_prompt = build_system_instruction(profile["language"], profile)
        usr_prompt = build_user_prompt(user_input, local_info, web_results)
    else:
        # GENERAL CONVERSATION PATH - BALANCE WEB AND AI KNOWLEDGE
        if web_results:
            # When web data IS available, use it and force specificity
            sys_prompt = f"""You are PathFinder, a helpful assistant. Respond in {profile["language"]}.

CRITICAL: You have REAL web search results. Use them to answer with specific facts (temperatures, dates, numbers).
Do NOT suggest visiting websites - extract and share the information directly from results."""
            
            usr_prompt = f"""Question: {user_input}

WEB SEARCH RESULTS (use these):
{web_results}

Answer using specific facts from above. Do not suggest checking websites."""
        else:
            # When web data NOT available, be friendly using AI knowledge
            sys_prompt = build_conversational_system_instruction(profile["language"])
            usr_prompt = build_conversational_prompt(user_input)

    with st.spinner("PathFinder is thinking..."):
        response_text = generate_with_retry(sys_prompt, usr_prompt)

    with st.chat_message("assistant"):
        st.markdown(response_text)
        
        # Check if user wants visuals for career-related questions
        wants_visuals = is_roadmap_request(user_input) or is_infographic_request(user_input)
        
        # Generate roadmap/flowchart if requested
        if is_career and is_roadmap_request(user_input):
            st.divider()
            st.subheader("[VISUAL] Career Roadmap")
            local_info = get_local_data(user_input)
            roadmap = generate_career_roadmap(user_input, local_info)
            st.markdown(roadmap)
            response_text += f"\n\n{roadmap}"
        
        # Generate infographic if requested (or if they want any visual and it's a career question)
        if is_career and (is_infographic_request(user_input) or (wants_visuals and "roadmap" not in user_input.lower())):
            st.divider()
            st.subheader("[CHARTS] Career Infographics")
            st.caption("Interactive charts - hover for details!")
            local_info = get_local_data(user_input)
            
            try:
                timeline_fig, salary_fig, skills_fig = generate_career_infographic(user_input, local_info)
                
                # Display charts in columns for better layout
                col1, col2 = st.columns(2)
                with col1:
                    st.plotly_chart(timeline_fig, use_container_width=True)
                    st.plotly_chart(skills_fig, use_container_width=True)
                with col2:
                    st.plotly_chart(salary_fig, use_container_width=True)
                
                response_text += "\n\n[Interactive infographics displayed above]"
            except Exception as e:
                st.error(f"Could not generate infographic: {e}")
    
    st.session_state.messages.append({"role": "assistant", "content": response_text})
    
    # Save assistant message to MongoDB
    save_message_to_db(st.session_state.conversation_id, "assistant", response_text)