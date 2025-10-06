# Deployment Checklist

Use this checklist to ensure a smooth migration from Cloudflare Workers to GCP Cloud Functions.

## Pre-Deployment

- [ ] Google Cloud Project created with billing enabled
- [ ] gcloud CLI installed and authenticated (`gcloud auth login`)
- [ ] Project ID set (`gcloud config set project YOUR_PROJECT_ID`)
- [ ] Required APIs enabled:
  - [ ] Cloud Functions API
  - [ ] Cloud Scheduler API
  - [ ] Cloud Storage API
- [ ] API keys obtained:
  - [ ] Perplexity API key
  - [ ] ElevenLabs API key
- [ ] Existing verification Cloud Function URL available
- [ ] Environment variables configured in `.env` file

## Deployment

- [ ] Navigate to gcp-podcast-generator directory
- [ ] Make deployment script executable (`chmod +x deploy.sh`)
- [ ] Set environment variables:
  ```bash
  export GOOGLE_CLOUD_PROJECT="your-project-id"
  export PERPLEXITY_API_KEY="your-key"
  export ELEVENLABS_API_KEY="your-key"
  export VERIFICATION_FUNCTION_URL="your-url"
  ```
- [ ] Run deployment script (`./deploy.sh`)
- [ ] Verify deployment success
- [ ] Note the deployed function URL

## Testing

### Function Testing
- [ ] Test topics API endpoint:
  ```bash
  curl https://YOUR_FUNCTION_URL/api/podcast-topics
  ```
- [ ] Test manual generation:
  ```bash
  curl -X POST https://YOUR_FUNCTION_URL \
    -H "Content-Type: application/json" \
    -d '{"trigger":"manual"}'
  ```
- [ ] Check function logs:
  ```bash
  gcloud functions logs read generate-podcasts --region us-central1
  ```

### Scheduler Testing
- [ ] Verify scheduler job created:
  ```bash
  gcloud scheduler jobs describe daily-podcast-generator --location us-central1
  ```
- [ ] Test scheduler manually:
  ```bash
  gcloud scheduler jobs run daily-podcast-generator --location us-central1
  ```

### Storage Testing
- [ ] Verify bucket created:
  ```bash
  gsutil ls gs://hark-ai-podcast-store
  ```
- [ ] Check storage permissions

## Frontend Update

- [ ] Update `hark.ai/src/services/backend.ts` with new GCP function URL
- [ ] Test frontend with new endpoints
- [ ] Verify CORS configuration works
- [ ] Test in both local and production environments

## Monitoring Setup

- [ ] Set up Cloud Logging alerts for errors
- [ ] Configure Cloud Monitoring dashboards
- [ ] Set up notification channels
- [ ] Test alerting system

## Parallel Running (Recommended)

- [ ] Keep Cloudflare Worker running during initial testing
- [ ] Monitor both systems for 24-48 hours
- [ ] Compare outputs between systems
- [ ] Verify data consistency

## Full Migration

- [ ] All tests passing
- [ ] No errors in logs
- [ ] Frontend working correctly
- [ ] Scheduler executing on time
- [ ] Storage operations successful

## Cleanup

- [ ] Disable Cloudflare Worker cron triggers
- [ ] Archive old R2 data if needed
- [ ] Update documentation
- [ ] Remove old deployment configurations

## Rollback Plan (If Needed)

- [ ] Re-enable Cloudflare Worker cron triggers
- [ ] Revert frontend changes
- [ ] Monitor for issues
- [ ] Investigate and fix problems
- [ ] Re-test GCP function

## Post-Migration

- [ ] Monitor system for 1 week
- [ ] Check cost usage
- [ ] Optimize performance if needed
- [ ] Update team documentation
- [ ] Celebrate successful migration! 🎉

## Emergency Contacts

- GCP Support: [Cloud Console Support](https://console.cloud.google.com/support)
- Documentation: [Cloud Functions Docs](https://cloud.google.com/functions/docs)
- Community: [Stack Overflow](https://stackoverflow.com/questions/tagged/google-cloud-functions)

## Notes

- Keep this checklist updated as you progress
- Document any issues encountered and their solutions
- Save function URLs and important configuration details
- Take screenshots of successful deployments for documentation

---

**Migration completed on:** ___________  
**Function URL:** ___________  
**Scheduler Job:** ___________  
**Storage Bucket:** ___________  
**Issues encountered:** ___________
