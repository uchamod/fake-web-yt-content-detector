document.addEventListener('DOMContentLoaded', function() {
  const analyzeBtn = document.getElementById('analyzeBtn');
  const loadingDiv = document.getElementById('loading');
  const resultsDiv = document.getElementById('results');
  const errorDiv = document.getElementById('error');
  
  analyzeBtn.addEventListener('click', async () => {
    try {
      // Reset UI
      errorDiv.style.display = 'none';
      resultsDiv.style.display = 'none';
      loadingDiv.style.display = 'block';
      analyzeBtn.disabled = true;
      
      // Get current tab URL
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      const url = tab.url;
      
      // Send URL to backend for analysis
      const response = await fetch('http://localhost:8000/analyze', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ url: url })
      });
      
      if (!response.ok) {
        throw new Error('Analysis failed. Please try again.');
      }
      
      const data = await response.json();
      displayResults(data);
      
    } catch (error) {
      errorDiv.textContent = error.message;
      errorDiv.style.display = 'block';
    } finally {
      loadingDiv.style.display = 'none';
      analyzeBtn.disabled = false;
    }
  });
  
  function displayResults(data) {
    resultsDiv.style.display = 'block';
    
    // Update scores
    updateScoreBar('truthfulnessScore', data.truthfulness_score);
    updateScoreBar('evidenceQuality', data.evidence_quality);
    updateScoreBar('feasibilityScore', data.practical_feasibility);
    
    // Display claims
    const claimsContainer = document.getElementById('claimsContainer');
    claimsContainer.innerHTML = '';
    
    data.claims.forEach(claim => {
      const claimDiv = document.createElement('div');
      claimDiv.className = 'claim-item';
      
      const verdictClass = getVerdictClass(claim.verdict);
      
      claimDiv.innerHTML = `
        <div class="claim-text">${escapeHtml(claim.claim)}</div>
        <div>
          <span class="verdict-${verdictClass}">${claim.verdict}</span>
          <span class="confidence">Confidence: ${(claim.confidence * 100).toFixed(1)}%</span>
        </div>
        <div class="evidence">${escapeHtml(claim.evidence)}</div>
      `;
      
      claimsContainer.appendChild(claimDiv);
    });
    
    // Display misleading statements if any
    const misleadingDiv = document.getElementById('misleadingContainer');
    if (data.misleading_statements && data.misleading_statements.length > 0) {
      misleadingDiv.style.display = 'block';
      misleadingDiv.innerHTML = `
        <strong>⚠️ Misleading Statements Found:</strong><br>
        ${data.misleading_statements.map(s => `• ${escapeHtml(s)}`).join('<br>')}
      `;
    }
  }
  
  function updateScoreBar(elementId, score) {
    const fill = document.getElementById(elementId);
    fill.style.width = score + '%';
    fill.textContent = score + '%';
  }
  
  function getVerdictClass(verdict) {
    const lower = verdict.toLowerCase();
    if (lower.includes('true') || lower.includes('accurate')) return 'true';
    if (lower.includes('false') || lower.includes('inaccurate')) return 'false';
    return 'misleading';
  }
  
  function escapeHtml(unsafe) {
    return unsafe
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }
});