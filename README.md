# 🌾 Rural Career Guide - AI Chatbot

An intelligent career guidance chatbot for rural Indian students, powered by SambaNova AI.

## Features

✨ **Real-time Web Search** - Live data retrieval using DuckDuckGo  
🎯 **Career Guidance** - Personalized career paths and training recommendations  
📊 **Visual Roadmaps** - Interactive flowcharts showing career progression  
📈 **Infographics** - Beautiful charts for salary, timeline, and skills  
🌐 **Multilingual** - Supports English, Hindi, Marathi, Telugu, Tamil  
💼 **Local Resources** - Training centers, scholarships, job portals for India  

## Quick Start

### Local Setup

1. Clone the repository:
```bash
git clone <your-repo-url>
cd Chatbot
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Create `.env` file:
```
SAMBANOVA_API_KEY=your_api_key_here
```

4. Run the app:
```bash
streamlit run app.py
```

## Deployment

### Streamlit Community Cloud (Recommended)

1. Push code to GitHub
2. Go to [share.streamlit.io](https://share.streamlit.io)
3. Connect your repository
4. Add API key in Secrets
5. Deploy!

### Environment Variables

Set these in your deployment platform:

- `SAMBANOVA_API_KEY` - Your SambaNova API key

## Technologies Used

- **Streamlit** - Web framework
- **OpenAI SDK** - For SambaNova API
- **DuckDuckGo Search** - Real-time web search
- **Plotly** - Interactive charts and infographics
- **DeepSeek-R1** - AI model via SambaNova

## Usage Examples

- "How to become a software developer?"
- "Show me an infographic for nurse career"
- "What is the temperature in Hyderabad?"
- "Create a roadmap for electrician career"

## License

MIT License

## Author

Created with ❤️ for rural Indian students
