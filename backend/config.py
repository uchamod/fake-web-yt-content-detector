import os
from dataclasses import dataclass

@dataclass
class Config:
    # API Keys
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyAiPp_O-g9En8JGtQjeiaqtzAza2qQuhPM")
   # OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "your-openai-api-key")
    
    # Model Selection
    USE_GEMINI = True  # Set to False to use GPT instead
    
    # Server
    HOST = "0.0.0.0"
    PORT = 8000
    
    # File paths
    TEMP_DIR = "temp"
    AUDIO_DIR = "audio"
    
    # Rate limiting
    MAX_CONTENT_LENGTH = 10000  # Maximum characters to analyze
    
config = Config()