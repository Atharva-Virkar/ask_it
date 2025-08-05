from groq import Groq

# Your API key
GROQ_API_KEY = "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"

def test_groq_api():
    try:
        # Initialize client
        client = Groq(api_key=GROQ_API_KEY)
        
        # Test request
        response = client.chat.completions.create(
            model="meta-llama/llama-4-scout-17b-16e-instruct",
            messages=[
                {"role": "user", "content": "Hello! Can you help me with SQL queries?"}
            ],
            max_tokens=100,
            temperature=0
        )
        
        print("✅ Groq API is working!")
        print(f"Response: {response.choices[0].message.content}")
        print(f"Model used: {response.model}")
        print(f"Tokens used: {response.usage.total_tokens}")
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_groq_api()