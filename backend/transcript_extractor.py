import os
import re
import tempfile
import logging
from typing import Optional, Tuple
from urllib.parse import urlparse, parse_qs

import trafilatura
from newspaper import Article
from youtube_transcript_api import YouTubeTranscriptApi
from pytube import YouTube
# Remove whisper import
# import whisper

logger = logging.getLogger(__name__)

class TranscriptExtractor:
    def __init__(self):
        # Remove or comment out Whisper model loading
        # self.model = whisper.load_model("base")
        pass
        
    def extract_video_id(self, url: str) -> Optional[str]:
        """Extract YouTube video ID from URL"""
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/)([a-zA-Z0-9_-]{11})',
            r'youtube\.com\/embed\/([a-zA-Z0-9_-]{11})',
            r'youtube\.com\/v\/([a-zA-Z0-9_-]{11})'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None
    
    def is_youtube_url(self, url: str) -> bool:
        """Check if URL is from YouTube"""
        return 'youtube.com' in url or 'youtu.be' in url
    
    async def extract_youtube_transcript(self, url: str) -> Tuple[Optional[str], str]:
        """
        Extract transcript from YouTube video
        Returns (transcript, source_type)
        """
        video_id = self.extract_video_id(url)
        if not video_id:
            return None, "unknown"
        
        try:
            # Try to get transcript using API first (fastest method)
            transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
            transcript_text = ' '.join([entry['text'] for entry in transcript_list])
            logger.info(f"Successfully extracted YouTube transcript for video {video_id}")
            return transcript_text, "youtube_transcript"
            
        except Exception as e:
            logger.warning(f"Could not get YouTube transcript via API: {e}")
            
            # If transcript not available, return error message
            error_msg = "No transcript available. This video may not have captions or auto-generated subtitles."
            logger.error(error_msg)
            return None, "youtube_no_transcript"
    
    async def extract_web_content(self, url: str) -> Tuple[Optional[str], str]:
        """Extract content from news article or website"""
        try:
            # Method 1: Try trafilatura first (faster and more accurate)
            downloaded = trafilatura.fetch_url(url)
            if downloaded:
                text = trafilatura.extract(downloaded)
                if text and len(text) > 100:
                    logger.info(f"Successfully extracted content with trafilatura from {url}")
                    return text[:5000], "website_trafilatura"
            
            # Method 2: Try newspaper3k
            article = Article(url)
            article.download()
            article.parse()
            
            if article.text and len(article.text) > 100:
                logger.info(f"Successfully extracted content with newspaper3k from {url}")
                return article.text[:5000], "website_newspaper"
            
        except Exception as e:
            logger.error(f"Failed to extract web content: {e}")
            
        return None, "website_failed"
    
    async def extract_content(self, url: str) -> dict:
        """Main method to extract content from any URL"""
        result = {
            "url": url,
            "content": None,
            "source_type": None,
            "error": None
        }
        
        try:
            if self.is_youtube_url(url):
                content, source_type = await self.extract_youtube_transcript(url)
            else:
                content, source_type = await self.extract_web_content(url)
            
            result["content"] = content
            result["source_type"] = source_type
            
            if not content:
                result["error"] = f"Failed to extract content from {source_type}"
                
        except Exception as e:
            result["error"] = str(e)
            logger.error(f"Content extraction failed: {e}")
            
        return result

# Initialize extractor
transcript_extractor = TranscriptExtractor()