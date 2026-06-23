# Job Outreach Automation

Automates job outreach with a local FastAPI discovery service and an n8n workflow.

## What it does

- Reads job rows from Google Sheets
- Finds HR contacts and public engineer profile URLs via public search indexes
- Drafts personalized HR emails with Gemini and sends them through Gmail
- Drafts LinkedIn connection notes and DMs for manual sending
- Logs sent emails and drafted messages back to Google Sheets

## Safety Notes

- This project does **not** log into LinkedIn.
- It does **not** scrape linkedin.com.
- It only uses public search results for engineer profile discovery.
- LinkedIn messages are drafted for you to send manually.

## Prerequisites

- Docker and Docker Compose
- A Google account with Gmail and Google Sheets access
- n8n OAuth credentials for Gmail and Google Sheets
- A Gemini API key
- Google Custom Search credentials for public profile discovery

## Project Layout

- `docker-compose.yml` - starts n8n and the discovery API
- `scraper/` - FastAPI discovery service
- `n8n/workflow.json` - automation workflow
- `data/` - local files used by the workflow, including `resume.pdf`
- `.env.example` - sample environment variables
- `.env` - local secrets and runtime configuration

## Setup

1. Copy the example env file and fill in values:

```bash
cp .env.example .env
```

2. Add your values to `.env`.

3. Place your resume at:

```text
/data/resume.pdf
```

4. Start the services:

```bash
docker compose up -d
```

5. Open n8n:

```text
http://localhost:5678
```

6. Verify the discovery API is healthy:

```text
http://localhost:8000/health
```

## Environment Variables

The main variables used by the project are:

- `N8N_HOST=localhost`
- `DISCOVERY_API_URL=http://discovery:8000`
- `GOOGLE_CSE_API_KEY`
- `GOOGLE_CSE_ID`

## Google Sheets Setup

The workflow expects a spreadsheet with 3 sheets:

- `Jobs` - input jobs list
- `HR Results` - sent HR emails log
- `LinkedIn Drafts` - manual LinkedIn message drafts

The current workflow is configured to use the spreadsheet ID:

```text
1ZgY9u1JyL2vYwFE7nWhTKIOqfcqp9mHKwZ4-fsat98E
```

## Workflow Setup in n8n

1. Import `n8n/workflow.json` into n8n.
2. Connect Google Sheets credentials.
3. Connect Gmail credentials.
4. Connect Gemini credentials.
5. Update the `Config` node with:
   - your email
   - your LinkedIn profile URL
   - resume path if needed
6. Run the workflow manually from the trigger node.

## Workflow Behavior

- Jobs are read from the `Jobs` sheet.
- Previously processed companies are skipped using the `HR Results` sheet.
- HR emails are sent automatically through Gmail.
- LinkedIn drafts are emailed to you for manual sending.

## Troubleshooting

- If the resume node fails, confirm `data/resume.pdf` exists and is mounted into the container.
- If Gmail or Sheets nodes fail, re-check OAuth credentials in n8n.
- If Gemini returns rate-limit errors, run fewer jobs per batch and wait before retrying.
- If Google Sheets column mappings do not load, make sure the spreadsheet ID is correct and the sheets exist with the expected names.

## Stopping the Stack

```bash
docker compose down
```
