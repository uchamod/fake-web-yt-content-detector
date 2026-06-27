from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl
import logging
from typing import Optional

from transcript_extractor import transcript_extractor
from content_analyzer import content_analyzer
from config import config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Fake News Detector API", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, restrict to your extension's origin
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class AnalysisRequest(BaseModel):
    url: HttpUrl

class AnalysisResponse(BaseModel):
    url: str
    content_type: Optional[str] = None
    claims: list
    truthfulness_score: int
    evidence_quality: int
    practical_feasibility: int
    misleading_statements: list
    overall_assessment: str
    error: Optional[str] = None

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_content(request: AnalysisRequest):
    """
    Main endpoint for content analysis
    """
    try:
        logger.info(f"Analyzing URL: {request.url}")
        
        # Step 1: Extract content
        extracted = await transcript_extractor.extract_content(str(request.url))
        
        if extracted.get("error"):
            logger.error(f"Content extraction failed: {extracted['error']}")
            raise HTTPException(status_code=422, detail=extracted["error"])
        
        content = extracted.get("content")
        if not content or len(content) < 50:
            raise HTTPException(status_code=422, detail="Insufficient content extracted")
        
        logger.info(f"Extracted content from {extracted['source_type']}")
        
        # Step 2: Analyze content
        analysis = await content_analyzer.analyze_content(content)
        
        if analysis.get("error"):
            logger.error(f"Analysis failed: {analysis['error']}")
            raise HTTPException(status_code=500, detail=analysis["error"])
        
        # Prepare response
        response = AnalysisResponse(
            url=str(request.url),
            content_type=extracted.get("source_type"),
            claims=analysis.get("claims", []),
            truthfulness_score=analysis.get("truthfulness_score", 0),
            evidence_quality=analysis.get("evidence_quality", 0),
            practical_feasibility=analysis.get("practical_feasibility", 0),
            misleading_statements=analysis.get("misleading_statements", []),
            overall_assessment=analysis.get("overall_assessment", "No assessment available"),
            error=None
        )
        
        logger.info(f"Analysis complete for {request.url}")
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Unexpected error analyzing {request.url}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "Fake News Detector API"}

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Fake News Detector API",
        "version": "1.0.0",
        "endpoints": {
            "/analyze": "POST - Analyze content from URL",
            "/health": "GET - Health check",
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=config.HOST,
        port=config.PORT,
        reload=True,
        log_level="info"
    )