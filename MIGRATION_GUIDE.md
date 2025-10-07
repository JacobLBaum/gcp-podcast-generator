# Migration Guide: Cloudflare Workers → GCP Cloud Functions

This guide walks you through migrating your podcast generation system from Cloudflare Workers to Google Cloud Platform.

## Pre-Migration Checklist

- [ ] Google Cloud Project created with billing enabled
- [ ] gcloud CLI installed and authenticated
- [ ] API keys for Perplexity and ElevenLabs available
- [ ] Existing verification Cloud Function deployed
- [ ] Backup of current Cloudflare Worker configuration

## Migration Steps

### 1. Prepare GCP Environment

```bash
# Install gcloud CLI (if not already installed)
# https://cloud.google.com/sdk/docs/install

# Authenticate
gcloud auth login
gcloud auth application-default login

# Set your project
gcloud config set project grand-water-467916-d8
```

### 2. Deploy the New Function

```bash
cd gcp-podcast-generator

# Copy and configure environment
cp env.example .env
# Edit .env with your actual values

# Load and export variables
set -a  # automatically export all variables
source .env
set +a  # turn off automatic export

# Deploy
chmod +x deploy.sh
./deploy.sh
```

### 3. Test the Migration

```bash
# Test the topics API
curl https://YOUR_FUNCTION_URL/api/podcast-topics

# Test manual generation
curl -X POST https://us-central1-your-project.cloudfunctions.net/generate-podcasts \
  -H "Content-Type: application/json" \
  -d '{"trigger":"manual"}'
```

### 4. Update Frontend

Update your frontend configuration:

```typescript
// In hark.ai/src/services/backend.ts
// Replace the old Cloudflare Worker URL with your new GCP function URL
const GCP_FUNCTION_URL = 'https://us-central1-your-project.cloudfunctions.net/generate-podcasts';
```

### 5. Verify Data Migration

Check that your existing data is accessible:

```bash
# List existing podcasts in Cloudflare R2
# (You'll need to manually migrate important data)

# Verify new storage structure
gsutil ls gs://hark-ai-podcast-store/podcasts/
```

### 6. Update Monitoring

Set up monitoring for the new GCP function:

```bash
# View logs
gcloud functions logs read generate-podcasts --region us-central1

# Set up alerts in Cloud Monitoring
```

## Parallel Running (Recommended)

To minimize downtime, run both systems in parallel:

### Phase 1: Deploy GCP Function
- Deploy the new GCP function
- Test thoroughly
- Keep Cloudflare Worker running

### Phase 2: Gradual Migration
- Update frontend to use GCP endpoints
- Monitor for issues
- Keep Cloudflare Worker as backup

### Phase 3: Full Migration
- Verify all functionality works
- Disable Cloudflare Worker cron triggers
- Monitor for 24-48 hours

### Phase 4: Cleanup
- Remove Cloudflare Worker deployment
- Archive old R2 data if needed

## Rollback Plan

If issues arise, you can quickly rollback:

### 1. Re-enable Cloudflare Worker
```bash
# In your Cloudflare dashboard, re-enable the cron trigger
# Or manually trigger the worker
```

### 2. Revert Frontend Changes
```typescript
// Revert backend.ts to use Cloudflare Worker URL
const CLOUDFLARE_WORKER_URL = 'https://daily-podcast-generator.jacoblbaum.workers.dev';
```

### 3. Monitor and Fix
- Identify issues with GCP function
- Fix and redeploy
- Test again

## Data Migration

### Storage Migration

If you need to migrate existing data from R2 to Cloud Storage:

```bash
# Install rclone for R2 access
rclone config

# Sync data (example)
rclone sync r2:hark-ai-podcast-store gs:hark-ai-podcast-store
```

### Database Migration

If you have any database dependencies:

1. Export data from current system
2. Import to new GCP database (Cloud SQL, Firestore, etc.)
3. Update function to use new database

## Configuration Mapping

| Cloudflare Worker | GCP Cloud Function | Notes |
|------------------|-------------------|-------|
| `env.DATA_BUCKET` | `storage.Client().bucket()` | Direct GCS client |
| `env.PERPLEXITY_API_KEY` | `os.environ['PERPLEXITY_API_KEY']` | Environment variable |
| `env.ELEVENLABS_API_KEY` | `os.environ['ELEVENLABS_API_KEY']` | Environment variable |
| `env.VERIFICATION_FUNCTION_URL` | `os.environ['VERIFICATION_FUNCTION_URL']` | Environment variable |
| Cron trigger | Cloud Scheduler | Separate service |

## Performance Comparison

| Metric | Cloudflare Worker | GCP Cloud Function |
|--------|------------------|-------------------|
| Cold Start | ~50ms | ~1-2 seconds |
| Execution Time | 30s (free), 15m (paid) | 9 minutes max |
| Memory | 128MB default | 512MB configured |
| Concurrent Executions | 1000 | 10 configured |
| Regional Availability | Global | us-central1 |

## Cost Analysis

### Cloudflare Workers (Current)
- Free tier: 100,000 requests/month
- Paid: $5/month for 10M requests + $0.50 per million additional

### GCP Cloud Functions (New)
- Invocations: $0.40 per million
- Compute time: $0.0000025 per GB-second
- Scheduler: $0.10 per job per month
- Storage: $0.020 per GB per month

**Estimated monthly cost**: $5-15 (depending on usage)

## Troubleshooting Common Issues

### 1. Authentication Errors
```bash
# Re-authenticate
gcloud auth login
gcloud auth application-default login

# Check project
gcloud config get-value project
```

### 2. API Key Issues
```bash
# Verify environment variables are set
gcloud functions describe generate-podcasts --region us-central1
```

### 3. Storage Permissions
```bash
# Grant necessary permissions
gsutil iam ch allUsers:objectViewer gs://your-bucket-name
```

### 4. Function Timeout
```bash
# Increase timeout in deployment
gcloud functions deploy generate-podcasts --timeout 540s
```

### 5. CORS Issues
```bash
# Check CORS headers in function response
curl -H "Origin: https://hark-ai.pages.dev" https://your-function-url/api/podcast-topics
```

## Post-Migration Validation

### Functional Tests
- [ ] Scheduled generation works
- [ ] Topics API returns correct data
- [ ] Scripts are generated and verified
- [ ] Audio is created and stored
- [ ] Failed podcasts are handled correctly

### Performance Tests
- [ ] Function responds within acceptable time
- [ ] Storage operations complete successfully
- [ ] No timeout issues during generation

### Integration Tests
- [ ] Frontend can fetch topics
- [ ] Verification function integration works
- [ ] External API calls succeed

## Monitoring Setup

### Cloud Logging
```bash
# View function logs
gcloud functions logs read generate-podcasts --region us-central1 --limit 50
```

### Cloud Monitoring
Set up alerts for:
- Function execution failures
- High error rates
- Unusual execution times
- Storage quota usage

### Custom Metrics
Monitor:
- Podcast generation success rate
- Average script length
- Audio generation time
- Verification pass/fail rates

## Maintenance

### Regular Tasks
- Monitor logs for errors
- Check API quotas and usage
- Review storage costs
- Update dependencies

### Updates
- Keep Python dependencies updated
- Monitor for API changes (Perplexity, ElevenLabs)
- Review and optimize function performance

## Support

For issues during migration:
1. Check the troubleshooting section above
2. Review Cloud Function logs
3. Test individual components
4. Contact support if needed

## Conclusion

This migration provides:
- Better integration with existing GCP services
- Improved monitoring and logging
- More predictable pricing
- Enhanced scalability

The migration is designed to be reversible, allowing you to rollback if needed while maintaining system availability.
