#!/bin/bash

# GCP Podcast Generator Deployment Script
# This script deploys the podcast generator Cloud Function and sets up the scheduler

set -e

# Configuration
PROJECT_ID=${GOOGLE_CLOUD_PROJECT:-"grand-water-467916-d8"}
REGION=${GCP_REGION:-"us-central1"}
FUNCTION_NAME="generate-podcasts"
SCHEDULER_JOB_NAME="daily-podcast-generator"
BUCKET_NAME=${STORAGE_BUCKET_NAME:-"hark-ai-podcast-store"}

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}🚀 Starting GCP Podcast Generator Deployment${NC}"

# Check if gcloud is installed and authenticated
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}❌ gcloud CLI is not installed. Please install it first.${NC}"
    exit 1
fi

# Check if user is authenticated
if ! gcloud auth list --filter=status:ACTIVE --format="value(account)" | grep -q .; then
    echo -e "${RED}❌ No active gcloud authentication found. Please run 'gcloud auth login' first.${NC}"
    exit 1
fi

# Set the project
echo -e "${YELLOW}📋 Setting project to: ${PROJECT_ID}${NC}"
gcloud config set project $PROJECT_ID

# Enable required APIs
echo -e "${YELLOW}🔧 Enabling required APIs...${NC}"
gcloud services enable cloudfunctions.googleapis.com
gcloud services enable cloudscheduler.googleapis.com
gcloud services enable storage.googleapis.com
gcloud services enable storage-api.googleapis.com

# Create storage bucket if it doesn't exist
echo -e "${YELLOW}📦 Creating storage bucket...${NC}"
if ! gsutil ls -b gs://$BUCKET_NAME &> /dev/null; then
    echo -e "${YELLOW}Creating bucket: gs://$BUCKET_NAME${NC}"
    gsutil mb gs://$BUCKET_NAME
else
    echo -e "${GREEN}✅ Bucket gs://$BUCKET_NAME already exists${NC}"
fi

# Check for required environment variables
echo -e "${YELLOW}🔍 Checking environment variables...${NC}"
if [ -z "$PERPLEXITY_API_KEY" ]; then
    echo -e "${RED}❌ PERPLEXITY_API_KEY environment variable is not set${NC}"
    exit 1
fi

if [ -z "$ELEVENLABS_API_KEY" ]; then
    echo -e "${RED}❌ ELEVENLABS_API_KEY environment variable is not set${NC}"
    exit 1
fi

if [ -z "$VERIFICATION_FUNCTION_URL" ]; then
    echo -e "${RED}❌ VERIFICATION_FUNCTION_URL environment variable is not set${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Environment variables check passed${NC}"

# Deploy the Cloud Function
echo -e "${YELLOW}☁️ Deploying Cloud Function...${NC}"
gcloud functions deploy $FUNCTION_NAME \
    --runtime python311 \
    --trigger-http \
    --allow-unauthenticated \
    --source . \
    --entry-point generate_podcasts \
    --region $REGION \
    --memory 512MB \
    --timeout 540s \
    --max-instances 10 \
    --set-env-vars="PERPLEXITY_API_KEY=$PERPLEXITY_API_KEY,ELEVENLABS_API_KEY=$ELEVENLABS_API_KEY,VERIFICATION_FUNCTION_URL=$VERIFICATION_FUNCTION_URL,STORAGE_BUCKET_NAME=$BUCKET_NAME,GOOGLE_CLOUD_PROJECT=$PROJECT_ID"

# Get the function URL
FUNCTION_URL="https://us-central1-grand-water-467916-d8.cloudfunctions.net/generate-podcasts"
echo -e "${GREEN}✅ Cloud Function deployed successfully${NC}"
echo -e "${GREEN}📍 $FUNCTION_NAME Function URL: $FUNCTION_URL${NC}"

# Create or update the Cloud Scheduler job
echo -e "${YELLOW}⏰ Setting up Cloud Scheduler...${NC}"

# Delete existing job if it exists
if gcloud scheduler jobs describe $SCHEDULER_JOB_NAME --location $REGION &> /dev/null; then
    echo -e "${YELLOW}Removing existing scheduler job...${NC}"
    gcloud scheduler jobs delete $SCHEDULER_JOB_NAME --location $REGION --quiet
fi

# Create new scheduler job
echo -e "${YELLOW}Creating new scheduler job...${NC}"
gcloud scheduler jobs create http $SCHEDULER_JOB_NAME \
    --schedule="0 14 * * *" \
    --uri="$FUNCTION_URL" \
    --http-method=POST \
    --headers="Content-Type=application/json" \
    --message-body='{"trigger":"scheduled"}' \
    --location $REGION \
    --time-zone="UTC"

echo -e "${GREEN}✅ Cloud Scheduler job created successfully${NC}"

# Display summary
echo -e "\n${GREEN}🎉 Deployment completed successfully!${NC}"
echo -e "${GREEN}📋 Summary:${NC}"
echo -e "  • Cloud Function: $FUNCTION_NAME"
echo -e "  • Function URL: $FUNCTION_URL"
echo -e "  • Scheduler Job: $SCHEDULER_JOB_NAME"
echo -e "  • Storage Bucket: gs://$BUCKET_NAME"
echo -e "  • Schedule: Daily at 5AM UTC (14:00 UTC)"
echo -e "\n${YELLOW}🔧 Next steps:${NC}"
echo -e "  1. Test the function: curl -X POST $FUNCTION_URL"
echo -e "  2. Check logs: gcloud functions logs read $FUNCTION_NAME --region $REGION"
echo -e "  3. Update your frontend to use: $FUNCTION_URL/api/podcast-topics"
echo -e "\n${YELLOW}⚠️  Make sure to set the following environment variables:${NC}"
echo -e "  • PERPLEXITY_API_KEY"
echo -e "  • ELEVENLABS_API_KEY"
echo -e "  • VERIFICATION_FUNCTION_URL"
