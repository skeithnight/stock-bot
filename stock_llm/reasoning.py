import os
import openai

# Set up OpenAI client (Requires OPENAI_API_KEY env var)
openai.api_key = os.getenv("OPENAI_API_KEY")

def generate_reasoning(symbol, action, confidence, technical, fundamental, news) -> str:
    """
    Uses an LLM to generate a human-readable explanation for a trading signal.
    """
    prompt = f"""
    You are a Principal Trading AI. Explain the following trading signal for the Indonesian stock market:
    
    Symbol: {symbol}
    Action: {action}
    Confidence: {confidence}%
    
    Technical Context: {technical}
    Fundamental Context: {fundamental}
    News Context: {news}
    
    Provide a professional, concise explanation of WHY this signal was generated in 3 bullet points.
    """
    
    # In a real environment, you'd call openai.ChatCompletion.create
    # For now, returning a mock response or executing the call if API key exists.
    if not openai.api_key:
        return f"- Strong technical breakout ({technical}).\n- Fundamental strength ({fundamental}).\n- Positive news ({news})."
        
    try:
        response = openai.ChatCompletion.create(
            model="gpt-4",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=150
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"Failed to generate reasoning: {e}"
