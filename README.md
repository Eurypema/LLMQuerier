# LLMQuerier

A Python command-line prototype developed during my internship at Sciencia Consulting. It compares editorial feedback from several language models and turns their overlapping suggestions into one review of an article.

## What it does

1. Accepts a web article, pasted text, a Google Doc, or a Google Doc containing a list of URLs.
2. Sends the article to OpenAI, Anthropic, and Perplexity concurrently for feedback on experience, expertise, authoritativeness, and trustworthiness (E-E-A-T).
3. Uses a separate OpenAI call to summarize the responses. It then compares sentence embeddings with cosine similarity to filter near-duplicate suggestions.
4. Prints the results and writes a consolidated report to a Google Doc.

The output is editorial feedback, not a verified search ranking or a substitute for reviewing the article yourself.

## Setup

The entry point is [`EEATMultithreaded.py`](EEATMultithreaded.py). The repository does not pin dependencies or a Python version. In a Python 3 virtual environment, install the packages imported by the script:

```bash
python -m pip install openai anthropic google-cloud-aiplatform selenium webdriver-manager beautifulsoup4 requests sentence-transformers google-auth google-api-python-client
```

- For Selenium-based page extraction, install Chrome or Chromium. The script also has an HTML extraction fallback.
- Enable the Google Docs and Google Drive APIs for your Google Cloud project and configure a Google service account. Share any input Google Doc with that service account. The script initializes Google credentials at startup, even when you intend to paste text.
- Set `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and `PERPLEXITY_API_KEY` to your own keys. Set `GOOGLE_APPLICATION_CREDENTIALS` to the path of your service-account JSON file. Keep all credentials out of the repository.
- **Before running:** In your local copy, replace the hard-coded output-sharing email in `drive_service.permissions().create(...)` with your own address, or remove that sharing call if you do not want the report shared.
- Check the model IDs in the script against the providers you use. They are hard-coded for the original prototype, and some may no longer be available.

## Run

```bash
python EEATMultithreaded.py
```

For a first run, choose **2** and paste a short, non-sensitive sample as a single input line, then choose **5** to start analysis. The script can make several billable API calls per article and sends the article text to third-party model providers. Use only material you are authorized to send to those services.
