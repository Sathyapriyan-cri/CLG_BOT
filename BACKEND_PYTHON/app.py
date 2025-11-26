from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import json
import PyPDF2
import requests
from dotenv import load_dotenv
import google.generativeai as genai
from datetime import datetime

load_dotenv()

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
TAVILY_KEY = os.getenv("TAVILY_API_KEY")

app = Flask(__name__)
CORS(app)

college_data = ""
sessions = {}

# ---------- Load PDF ----------
def load_pdf():
    global college_data
    try:
        with open("college.pdf", "rb") as f:
            reader = PyPDF2.PdfReader(f)
            text = ""
            for page in reader.pages:
                ptext = page.extract_text()
                if ptext:
                    text += ptext + "\n"
        college_data = text
        print("PDF Loaded Successfully!")
    except Exception as e:
        print("Error loading PDF:", e)

load_pdf()

# ---------- Web Search ----------
def search_web(query):
    url = "https://api.tavily.com/search"
    payload = {
        "api_key": TAVILY_KEY,
        "query": query,
        "max_results": 5
    }
    try:
        res = requests.post(url, json=payload)
        data = res.json()
        results = "\n\n".join([r["content"] for r in data["results"]])
        return results
    except:
        return ""
    

# ---------- Chat API ----------
@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.json
        message = data["message"]
        session_id = data["sessionId"]

        if session_id not in sessions:
            sessions[session_id] = []

        # Store user message
        sessions[session_id].append({"role": "user", "content": message})

        # ---- DATE & TIME DETECTION ----
        date_keywords = ["date", "today", "time", "day"]
        if any(word in message.lower() for word in date_keywords):
            from datetime import datetime
            now = datetime.now()
            current_date = now.strftime("%B %d, %Y")
            current_time = now.strftime("%I:%M %p")
            reply = f"Today's date is {current_date}, and the current time is {current_time}."
            sessions[session_id].append({"role": "assistant", "content": reply})
            return jsonify({"reply": reply})

        # ---- Web search keywords ----
        web_keywords = ["score", "weather", "who is", "news", "match", "live", "update"]
        use_web = any(k in message.lower() for k in web_keywords)

        web_info = ""
        if use_web:
            try:
                web_info = search_web(message)
            except:
                web_info = "(Web search failed)"

        # ---- Build prompt ----
        prompt = f"""
You are CampusGuide AI.

College Information:
--------------------
{college_data}

Live Web Search Results:
------------------------
{web_info}

Chat History:
{json.dumps(sessions[session_id])}

User Message: {message}

Rules:
- If the question is about college → use only PDF.
- If the question is general → use web search + your own reasoning.
- If web search fails → answer normally using LLM reasoning.
"""

        # ---- Correct Gemini Model ----
        model = genai.GenerativeModel("models/gemini-2.0-flash")

        response = model.generate_content(prompt)
        reply = response.text

        sessions[session_id].append({"role": "assistant", "content": reply})

        return jsonify({"reply": reply})

    except Exception as e:
        print("Backend Error:", e)
        return jsonify({"reply": f"⚠ Server error: {e}"}), 500



if __name__ == "__main__":
    app.run(port=4000)
