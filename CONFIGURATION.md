# FINTA Configuration Guide

## Setup Instructions

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Gemini API Setup
1. Go to https://makersuite.google.com/app/apikey
2. Create a new API key
3. Set the environment variable:
   ```bash
   # Windows
   set GEMINI_API_KEY=your_api_key_here
   
   # Linux/Mac
   export GEMINI_API_KEY=your_api_key_here
   ```

### 3. Run the Application
```bash
python app.py
```

### 4. Access the Application
- Open your browser to http://localhost:5000
- You'll be redirected to the login page
- Use any of these demo credentials:
  - admin / password123
  - trader / finance2024
  - analyst / marketdata
  - user1 / demo123
  - investor / stocks2024

## Features Added

### Login System
- Clean, modern login page with gradient background
- Session-based authentication
- Demo user accounts for testing
- Logout functionality

### Gemini AI Integration
- AI-powered chart summaries
- Professional analysis generation
- Risk assessment and market sentiment
- Easy-to-use "Generate AI Summary" button

### Security
- Session management
- Login required for dashboard access
- Secure password handling (demo only)

## API Usage Example

The Gemini integration works by sending technical analysis data to Google's Gemini API:

```python
import google.generativeai as genai

genai.configure(api_key="YOUR_API_KEY")
model = genai.GenerativeModel('gemini-pro')
summary = model.generate_content(f"Summarize this graph output: {graph_data}")
print(summary.text)
```

## Notes
- The application uses in-memory session storage
- Demo passwords are hardcoded for testing purposes
- In production, implement proper user database and password hashing
- Change the Flask secret key in production

