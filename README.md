# GCP Podcast Generator

A Google Cloud Function that generates daily podcasts using AI, migrated from Cloudflare Workers.

## Overview

This project migrates the podcast generation logic from Cloudflare Workers to Google Cloud Platform, providing better integration with existing GCP services and improved cost efficiency.

## Features

- **Scheduled Generation**: Automatically generates podcasts on a daily schedule
- **Manual Trigger**: Generate specific podcasts on-demand via API
- **Multi-topic Support**: Configurable podcast topics (weekly news, medical topics, AI impacts)
- **Historical Context**: Automatically retrieves previous podcasts (last 30 days, max 4) and instructs the LLM to avoid repeating information
- **Script Verification**: Integrates with existing GCP verification function
- **Text-to-Speech**: Converts scripts to audio using ElevenLabs
- **Storage**: Stores scripts, audio, and verification results in Google Cloud Storage
- **API Endpoint**: Serves available podcast topics to frontend

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│ Cloud Scheduler │───▶│ Cloud Function   │───▶│ Cloud Storage   │
│ (Daily 5AM UTC) │    │ (generate-       │    │ (Podcasts &     │
│                 │    │  podcasts)       │    │  Failed)        │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                              │
                              ▼
                       ┌──────────────────┐
                       │ Verification     │
                       │ Cloud Function   │
                       │ (Existing)       │
                       └──────────────────┘
                              │
                              ▼
                       ┌──────────────────┐
                       │ Perplexity API   │
                       │ (Script Gen)     │
                       └──────────────────┘
                              │
                              ▼
                       ┌──────────────────┐
                       │ ElevenLabs API   │
                       │ (Text-to-Speech) │
                       └──────────────────┘
```

## Prerequisites

1. **Google Cloud Project** with billing enabled
2. **gcloud CLI** installed and authenticated
3. **API Keys**:
   - Perplexity API key
   - ElevenLabs API key
4. **Existing Verification Function** deployed in GCP

## Installation

### 1. Clone and Setup

```bash
cd gcp-podcast-generator
cp env.example .env
# Edit .env with your actual values
```

### 2. Configure Environment Variables

Edit `.env` file with your actual values:

```bash
# GCP Configuration
GOOGLE_CLOUD_PROJECT=your-project-id
GCP_REGION=us-central1
STORAGE_BUCKET_NAME=hark-ai-podcast-store

# API Keys
PERPLEXITY_API_KEY=your-perplexity-api-key
ELEVENLABS_API_KEY=your-elevenlabs-api-key

# Verification Function URL
VERIFICATION_FUNCTION_URL=https://your-region-your-project.cloudfunctions.net/verify-podcast-script
```

### 3. Deploy

```bash
# Make deployment script executable
chmod +x deploy.sh

# Set environment variables and deploy
export GOOGLE_CLOUD_PROJECT="your-project-id"
export PERPLEXITY_API_KEY="your-key"
export ELEVENLABS_API_KEY="your-key"
export VERIFICATION_FUNCTION_URL="your-url"

./deploy.sh
```

## Configuration

### Podcast Topics

Edit the `get_podcast_configs()` function in `main.py` to configure:

- **Topic names** and descriptions
- **Generation frequency** (daily, weekly, monthly)
- **System prompts** for AI generation
- **User prompts** with specific instructions
- **Temperature** and token limits

### Scheduling

The default schedule runs daily at 5AM UTC. To modify:

```bash
gcloud scheduler jobs update http daily-podcast-generator \
    --location us-central1 \
    --schedule="0 14 * * *"  # Change this cron expression
```

## API Endpoints

### GET /api/podcast-topics

Returns available podcast topics for the current date.

**Response:**
```json
[
  {
    "topic": "weekly_news",
    "duration": "5"
  },
  {
    "topic": "ankylosing_spondylitis", 
    "duration": "5"
  }
]
```

### POST /

Triggers podcast generation (used by Cloud Scheduler).

**Request Body:**
```json
{
  "trigger": "scheduled"
}
```

**Response:**
```json
{
  "status": "completed",
  "successful_generations": 2,
  "failed_generations": 0,
  "date": "2024-01-15"
}
```

## Storage Structure

### Successful Podcasts
```
gs://bucket-name/podcasts/
├── 2024-01-15/
│   ├── weekly_news/
│   │   └── 5/
│   │       └── default/
│   │           ├── script.txt
│   │           ├── audio.mp3
│   │           └── verification.json
│   └── ai_societal_impacts/
│       └── 5/
│           └── default/
│               ├── script.txt
│               ├── audio.mp3
│               └── verification.json
```

### Failed Podcasts
```
gs://bucket-name/failed_podcasts/
├── 2024-01-15/
│   └── weekly_news/
│       └── 5/
│           ├── script.txt
│           ├── verification.json
│           └── failure_summary.json
```

## Monitoring and Logging

### View Logs
```bash
gcloud functions logs read generate-podcasts --region us-central1
```

### Monitor Scheduler
```bash
gcloud scheduler jobs describe daily-podcast-generator --location us-central1
```

### Check Storage
```bash
gsutil ls gs://your-bucket-name/podcasts/
```

## Testing

### Local Testing
```bash
python test-local.py
```

### Manual Trigger

Trigger generation of a specific podcast by providing the topic in the POST body:

**Available Topics:**
- `weekly_news` - Weekly news podcast
- `ankylosing_spondylitis` - Monthly AS research updates
- `ai_societal_impacts` - Monthly AI societal impacts

**Basic Usage (with default duration):**
```bash
curl -X POST https://us-central1-grand-water-467916-d8.cloudfunctions.net/generate-podcasts \
  -H "Content-Type: application/json" \
  -d '{"topic":"weekly_news"}'
```

**With Custom Duration:**
```bash
curl -X POST https://your-region-your-project.cloudfunctions.net/generate-podcasts \
  -H "Content-Type: application/json" \
  -d '{"topic":"ai_societal_impacts", "duration":"10"}'
```

**Scheduled Generation (no parameters):**
```bash
# Generates all podcasts scheduled for today
curl -X POST https://your-region-your-project.cloudfunctions.net/generate-podcasts \
  -H "Content-Type: application/json"
```

**Response Format:**
```json
{
  "status": "success",
  "topic": "weekly_news",
  "duration": "5",
  "verification_passed": true,
  "date": "2025-10-07",
  "message": "Successfully generated podcast for weekly_news"
}
```

## Historical Context Feature

The podcast generator automatically includes context from previous podcasts to avoid repetition:

### How It Works

1. **Automatic Retrieval**: Before generating a new podcast, the system automatically fetches previous podcasts for the same topic from Cloud Storage
2. **Time Window**: Only podcasts from the last 30 days are considered
3. **Limit**: Maximum of 4 previous podcasts are included (most recent first)
4. **Prompt Enhancement**: Previous podcast scripts are prepended to the generation prompt with clear instructions to avoid repetition

### Benefits

- ✅ **No Repetition**: LLM is explicitly instructed not to repeat information from previous episodes
- ✅ **Fresh Content**: Ensures each podcast covers new developments and topics
- ✅ **Context Aware**: The AI understands what has already been covered
- ✅ **Automatic**: Works for both scheduled and manual generation

### Example Prompt Structure

```
---PREVIOUS PODCASTS CONTEXT---
Below are scripts from previous podcasts on this topic. Please ensure you do NOT repeat information...

PREVIOUS PODCAST #1 (Date: 2025-09-30):
[Full script from previous podcast]
================================================================================

PREVIOUS PODCAST #2 (Date: 2025-09-23):
[Full script from previous podcast]
================================================================================

---END OF PREVIOUS PODCASTS CONTEXT---

IMPORTANT: Review the previous podcasts above and make sure to cover ONLY NEW information...

[Original user prompt follows]
```

### Implementation Details

- **Efficient Date Iteration**: Iterates backwards from yesterday, day by day (not listing all podcasts)
- **Smart Stopping**: Stops when either 4 podcasts are found OR 30 days back is reached
- **Path Pattern**: Queries specific date paths: `podcasts/{date}/{topic}/{duration}/default/script.txt`
- **Chronological Order**: Returns podcasts in reverse chronological order (most recent first)
- **Error Handling**: Gracefully handles missing dates and errors (returns empty list if fetch fails)
- **Universal**: Applies to all podcast types (weekly_news, ankylosing_spondylitis, ai_societal_impacts)
- **Performance**: Only queries necessary date prefixes, not the entire bucket

## Migration from Cloudflare Workers

### Key Differences

| Aspect | Cloudflare Worker | GCP Cloud Function |
|--------|------------------|-------------------|
| Runtime | JavaScript | Python |
| Storage | R2 | Cloud Storage |
| Scheduling | Cron triggers | Cloud Scheduler |
| Pricing | Pay per request | Pay per invocation + time |
| Cold starts | Minimal | ~1-2 seconds |
| Timeout | 30s (free), 15m (paid) | 9 minutes |

### Migration Steps Completed

1. ✅ **Function Logic**: Converted JavaScript to Python
2. ✅ **Storage**: Migrated from R2 to Cloud Storage
3. ✅ **Scheduling**: Set up Cloud Scheduler
4. ✅ **Frontend**: Updated to use GCP endpoints
5. ✅ **Deployment**: Automated deployment scripts

### Benefits of Migration

- **Unified Platform**: Everything in GCP ecosystem
- **Better Integration**: Native integration with existing verification function
- **Enhanced Monitoring**: Cloud Logging and Monitoring
- **Cost Efficiency**: Better pricing for scheduled tasks
- **Scalability**: Automatic scaling based on demand

## Troubleshooting

### Common Issues

1. **Authentication Errors**
   ```bash
   gcloud auth login
   gcloud config set project YOUR_PROJECT_ID
   ```

2. **API Key Issues**
   - Verify environment variables are set correctly
   - Check API key permissions and quotas

3. **Storage Permissions**
   ```bash
   gsutil iam ch allUsers:objectViewer gs://your-bucket-name
   ```

4. **Function Timeout**
   - Increase timeout in deployment script
   - Optimize API calls and reduce processing time

### Debug Mode

Enable debug logging by setting environment variable:
```bash
gcloud functions deploy generate-podcasts --set-env-vars DEBUG=true
```

## Cost Estimation

### Monthly Costs (approximate)

- **Cloud Function**: $0.40 per million invocations + $0.0000025 per GB-second
- **Cloud Scheduler**: $0.10 per job per month
- **Cloud Storage**: $0.020 per GB per month
- **API Calls**: Varies by provider (Perplexity, ElevenLabs)

**Estimated total**: $5-15/month depending on usage

## Security Considerations

1. **API Keys**: Store in environment variables, never in code
2. **CORS**: Configured for your frontend domain only
3. **Access Control**: Function is publicly accessible but rate-limited
4. **Storage**: Bucket permissions configured for appropriate access

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

This project is licensed under the MIT License.
