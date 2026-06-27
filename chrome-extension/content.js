// Content script for page interaction
chrome.runtime.onMessage.addListener((request, sender, sendResponse) => {
  if (request.action === 'getPageContent') {
    const content = {
      title: document.title,
      text: document.body.innerText.substring(0, 5000), // Limit text length
      url: window.location.href
    };
    sendResponse(content);
  }
  return true;
});