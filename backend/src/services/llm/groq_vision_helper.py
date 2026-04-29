"""
Groq Vision API Helper
Uses GROQ_VISION_KEY from .env for image analysis
"""

import os
import base64
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

# Initialize Groq Vision client
GROQ_VISION_KEY = os.getenv("GROQ_VISION_KEY")
if not GROQ_VISION_KEY:
    print("⚠️  GROQ_VISION_KEY not found in .env")
    groq_vision_client = None
else:
    groq_vision_client = Groq(api_key=GROQ_VISION_KEY)
    print("✅ Groq Vision initialized")


def analyze_image_with_groq(image_bytes: bytes, prompt: str) -> str:
    """
    Analyze an image using Groq's llama-3.2-90b-vision-preview model
    
    Args:
        image_bytes: Raw image bytes
        prompt: Question/instruction for the image
        
    Returns:
        str: Vision model's response
        
    Raises:
        Exception: If API call fails
    """
    if not groq_vision_client:
        raise Exception("Groq Vision client not initialized. Check GROQ_VISION_KEY in .env")
    
    try:
        # Encode image to base64
        image_base64 = base64.b64encode(image_bytes).decode('utf-8')
        
        # Groq Vision API call
        response = groq_vision_client.chat.completions.create(
            model="llama-3.2-90b-vision-preview",  # Groq's vision model
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{image_base64}"
                            }
                        }
                    ]
                }
            ],
            temperature=0.2,  # Lower temperature for more focused descriptions
            max_tokens=150,   # Limit response length
        )
        
        # Extract response text
        description = response.choices[0].message.content.strip()
        return description
        
    except Exception as e:
        error_msg = str(e)
        if "429" in error_msg or "rate_limit" in error_msg.lower():
            raise Exception(f"Groq Vision rate limit: {error_msg}")
        else:
            raise Exception(f"Groq Vision error: {error_msg}")


# Alias for compatibility with existing code
def vision_analyze(image_bytes: bytes, prompt: str) -> str:
    """
    Alias for analyze_image_with_groq for backward compatibility
    """
    return analyze_image_with_groq(image_bytes, prompt)


if __name__ == "__main__":
    # Test the vision API
    print("Testing Groq Vision API...")
    
    # Create a simple test image (1x1 pixel)
    from PIL import Image as PILImage
    import io
    
    test_image = PILImage.new('RGB', (100, 100), color='red')
    img_bytes = io.BytesIO()
    test_image.save(img_bytes, format='JPEG')
    img_bytes = img_bytes.getvalue()
    
    try:
        result = vision_analyze(img_bytes, "What color is this image?")
        print(f"✅ Groq Vision test successful!")
        print(f"Response: {result}")
    except Exception as e:
        print(f"❌ Test failed: {e}")