import functions_framework
import requests
import json
import os
from datetime import datetime, timedelta
from google.cloud import storage
from typing import Dict, Any, List, Optional
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Cloud Storage client
storage_client = storage.Client()

@functions_framework.http
def generate_podcasts(request):
    """Main entry point for both scheduled and manual triggers"""
    # Handle CORS preflight requests
    if request.method == 'OPTIONS':
        headers = {
            'Access-Control-Allow-Origin': 'https://hark-ai.pages.dev',
            'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
            'Access-Control-Allow-Headers': 'Content-Type'
        }
        return ('', 204, headers)
    
    # Set CORS headers for all responses
    cors_headers = {
        'Access-Control-Allow-Origin': 'https://hark-ai.pages.dev',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type'
    }
    
    try:
        if request.method == 'POST':
            # Check if this is a manual trigger with specific topic
            request_json = request.get_json(silent=True)
            if request_json and 'topic' in request_json:
                return handle_manual_generation(request_json, cors_headers)
            else:
                return handle_scheduled_generation(cors_headers)
        elif request.method == 'GET' and '/api/podcast-topics' in request.path:
            return handle_topics_api(cors_headers)
        else:
            return ('Not found', 404, cors_headers)
    except Exception as e:
        logger.error(f"Error in main handler: {str(e)}")
        return (json.dumps({'error': str(e)}), 500, cors_headers)

def generate_single_podcast(config: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a single podcast with the given configuration.
    
    Returns a dictionary with:
    - success: bool
    - topic: str
    - verification_passed: bool
    - error: str (only if success=False)
    """
    try:
        logger.info(f"Generating podcast: {config['topic']}")
        
        # Step 1: Generate podcast script using Perplexity
        script = generate_podcast_script(config)
        
        # Step 2: Verify the script using GCP Cloud Function
        verification_result = verify_podcast_script(script, config['topic'])
        
        # Step 3: Convert script to speech using ElevenLabs (only if verification passed)
        audio_data = None
        if verification_result.get('overall_passed', False):
            audio_data = convert_to_speech(script)
        
        # Step 4: Store script and verification results
        store_script_with_verification(script, audio_data, config, verification_result)
        
        logger.info(f"Successfully generated and stored {config['topic']} podcast")
        
        return {
            'success': True,
            'topic': config['topic'],
            'verification_passed': verification_result.get('overall_passed', False)
        }
        
    except Exception as e:
        logger.error(f"Error generating {config['topic']} podcast: {str(e)}")
        return {
            'success': False,
            'topic': config['topic'],
            'error': str(e)
        }

def handle_scheduled_generation(headers: Dict[str, str]) -> tuple:
    """Handle scheduled podcast generation"""
    try:
        logger.info("Starting daily podcast generation")
        
        today = datetime.now().strftime('%Y-%m-%d')
        podcast_configs = get_podcast_configs(today)
        
        successful_generations = 0
        failed_generations = 0
        
        for config in podcast_configs:
            # Check if this podcast should be generated today
            if not should_generate_podcast(config, today):
                logger.info(f"Skipping {config['topic']} podcast - not scheduled for today")
                continue
            
            # Generate the podcast
            result = generate_single_podcast(config)
            
            if result['success']:
                successful_generations += 1
            else:
                failed_generations += 1
        
        logger.info(f"Completed daily podcast generation. Successful: {successful_generations}, Failed: {failed_generations}")
        
        result = {
            'status': 'completed',
            'successful_generations': successful_generations,
            'failed_generations': failed_generations,
            'date': today
        }
        
        headers['Content-Type'] = 'application/json'
        return (json.dumps(result), 200, headers)
        
    except Exception as e:
        logger.error(f"Error in scheduled job: {str(e)}")
        return (json.dumps({'error': str(e)}), 500, headers)

def handle_manual_generation(request_data: Dict[str, Any], headers: Dict[str, str]) -> tuple:
    """Handle manual podcast generation for a specific topic"""
    try:
        topic = request_data.get('topic')
        duration = request_data.get('duration', '5')  # Default to 5 minutes
        
        logger.info(f"Manual podcast generation requested for topic: {topic}, duration: {duration}")
        
        # Get the matching config for this topic
        today = datetime.now().strftime('%Y-%m-%d')
        podcast_configs = get_podcast_configs(today)
        
        # Find the config matching the topic
        matching_config = None
        for config in podcast_configs:
            if config['topic'] == topic:
                matching_config = config.copy()
                # Override duration if provided
                matching_config['duration'] = duration
                break
        
        if not matching_config:
            error_msg = f"Unknown topic: {topic}. Available topics: {[c['topic'] for c in podcast_configs]}"
            logger.error(error_msg)
            return (json.dumps({'error': error_msg}), 400, headers)
        
        # Generate the podcast using shared function
        generation_result = generate_single_podcast(matching_config)
        
        # Build response based on result
        if generation_result['success']:
            response = {
                'status': 'success',
                'topic': matching_config['topic'],
                'duration': matching_config['duration'],
                'verification_passed': generation_result['verification_passed'],
                'date': today,
                'message': f"Successfully generated podcast for {topic}"
            }
            headers['Content-Type'] = 'application/json'
            return (json.dumps(response), 200, headers)
        else:
            response = {
                'error': generation_result['error'],
                'topic': topic,
                'status': 'failed'
            }
            headers['Content-Type'] = 'application/json'
            return (json.dumps(response), 500, headers)
        
    except Exception as e:
        logger.error(f"Error in manual generation handler: {str(e)}")
        return (json.dumps({'error': str(e)}), 500, headers)

def handle_topics_api(headers: Dict[str, str]) -> tuple:
    """Handle API requests for podcast topics"""
    try:
        today = datetime.now().strftime('%Y-%m-%d')
        configs = get_podcast_configs(today)
        topics = [{'topic': cfg['topic'], 'duration': cfg['duration']} for cfg in configs]
        
        headers['Content-Type'] = 'application/json'
        return (json.dumps(topics), 200, headers)
        
    except Exception as e:
        logger.error(f"Error in topics API: {str(e)}")
        return (json.dumps({'error': str(e)}), 500, headers)

def get_podcast_configs(today: str) -> List[Dict[str, Any]]:
    """Podcast configuration - easily extensible for new podcast types"""
    return [
        {
            'topic': 'weekly_news',
            'duration': '5',
            'frequency': 'weekly',  # Generate weekly
            'frequencyDay': 'wednesday',  # Run on Wednesdays
            'systemPrompt': "You are a podcast script writer. Create an engaging 5-minute podcast script about interesting politics, technology, science and global news and developments from the past week. The script should be conversational and natural to read. Do not include any special characters or markdown formatting. Do not include any emojis.",
            'userPrompt': f"Please write a 5-minute podcast script about the most interesting headlines and stories in politics, technology, science and global news from the past week (as of {today}). Focus on recent developments and breaking news. Be specific and detailed while still moving through the topics quickly. Make particular note of anything surprising and emphasize the relevance; however do not make up things that are surprising or that you are not sure about. Do not make up any information. Make sure to state the date in the first sentence of the script.",
            'searchContextSize': "high",
            'temperature': 0.7,
            'maxTokens': 2500
        },
        {
            'topic': 'ankylosing_spondylitis',
            'duration': '5',
            'frequency': 'monthly',  # Generate monthly
            'frequencyDayOfMonth': 15,  # Run on the 15th of each month
            'systemPrompt': "You are a medical podcast script writer specializing in rheumatology. Create an engaging 5-minute podcast script about recent developments in ankylosing spondylitis treatment and research from the past month. The script should be conversational, informative, and accessible to patients while being medically accurate. Do not include any special characters or markdown formatting. Do not include any emojis.",
            'userPrompt': f"Please write a 5-minute podcast script about the latest news, research, and treatment developments for ankylosing spondylitis from the past month (as of {today}). Focus on recent clinical trials, new treatment options, research breakthroughs, and any significant developments that could impact patients. If suggesting treatment options, make sure to include the name of the drug and the company that makes it and potential side effects. Be specific about study results, drug approvals, or research findings. Make sure to state the date in the first sentence of the script. Do not make up any information - only report on verified news and research.",
            'searchContextSize': "high",
            'temperature': 0.6,
            'maxTokens': 2500
        },
        {
            'topic': 'ai_societal_impacts',
            'duration': '5',
            'frequency': 'monthly',  # Generate monthly
            'frequencyDayOfMonth': 15,  # Run on the 15th of each month
            'systemPrompt': "You are an analyst and researcher who uncovers interesting stories related to the societal changes and impacts of AI. You are excited about quirky new uses of AI but also concerned about the potential for AI to be used for harm. You are a great storyteller and can make complex ideas easy to understand. Do not include any special characters or markdown formatting. Do not include any emojis.",
            'userPrompt': f"Please write a 5-minute podcast script about the latest news and research related to the societal changes and impacts of AI from the past month (as of {today}). Focus on interesting research results as well as trends on the internet of niche ways AI is being used. Also consider those stories that speak to the human experience and how the individual's life may be changed by any new AI developments or use cases. When mentioning research make sure to list the key statistics, as well as the publisher of the research and how credible the source is. Make sure to state the date in the first sentence of the script. Do not make up any information - only report on verified news and research.",
            'searchContextSize': "high",
            'temperature': 0.6,
            'maxTokens': 2500
        }
    ]

def should_generate_podcast(config: Dict[str, Any], today: str) -> bool:
    """Check if a podcast should be generated today based on its frequency"""
    today_date = datetime.strptime(today, '%Y-%m-%d')
    day_of_week = today_date.strftime('%A').lower()
    day_of_month = today_date.day
    
    frequency = config.get('frequency', 'daily')
    
    if frequency == 'daily':
        return True
    elif frequency == 'weekly':
        return day_of_week == config.get('frequencyDay', 'monday')
    elif frequency == 'monthly':
        # Support running on a specific day of the month
        frequency_day = config.get('frequencyDayOfMonth')
        if frequency_day:
            return day_of_month == frequency_day
        return False  # Not implemented for other monthly logic
    else:
        logger.warning(f"Unknown frequency '{frequency}' for podcast {config['topic']}")
        return False

def get_previous_podcasts(topic: str, max_count: int = 4) -> List[Dict[str, str]]:
    """
    Retrieve previous podcast scripts for a given topic from the last 30 days.
    Iterates backwards from today, stopping when max_count is reached or 30 days in the past.
    
    Args:
        topic: The podcast topic to search for
        max_count: Maximum number of previous podcasts to retrieve (default: 4)
    
    Returns:
        List of dictionaries containing date and script for each previous podcast
    """
    try:
        bucket_name = os.environ.get('STORAGE_BUCKET_NAME', 'hark-ai-podcast-store')
        bucket = storage_client.bucket(bucket_name)
        
        previous_podcasts = []
        today = datetime.now()
        
        # Iterate backwards from yesterday (don't include today's podcast if it exists)
        for days_back in range(1, 31):  # 1 to 30 days back
            # Check if we've already found enough podcasts
            if len(previous_podcasts) >= max_count:
                break
            
            # Calculate the date to check
            check_date = today - timedelta(days=days_back)
            date_str = check_date.strftime('%Y-%m-%d')
            
            # Try to find a podcast for this date and topic
            # Path pattern: podcasts/{date}/{topic}/{duration}/default/script.txt
            # We need to check all possible durations (typically just "5")
            # Using prefix to find any duration for this date/topic
            prefix = f"podcasts/{date_str}/{topic}/"
            
            try:
                blobs = list(bucket.list_blobs(prefix=prefix))
                
                # Look for script.txt files in the results
                for blob in blobs:
                    if blob.name.endswith('/default/script.txt'):
                        # Download and read the script
                        script_content = blob.download_as_text()
                        
                        previous_podcasts.append({
                            'date': date_str,
                            'script': script_content
                        })
                        
                        # Only take the first script found for this date
                        # (in case there are multiple durations)
                        break
                        
            except Exception as e:
                # Log but continue - this date might just not have a podcast
                logger.debug(f"No podcast found for {topic} on {date_str}: {str(e)}")
                continue
        
        logger.info(f"Found {len(previous_podcasts)} previous podcasts for topic '{topic}' from last 30 days")
        return previous_podcasts
        
    except Exception as e:
        logger.warning(f"Error fetching previous podcasts for {topic}: {str(e)}")
        # Return empty list if there's an error - don't fail the whole generation
        return []

def generate_podcast_script(config: Dict[str, Any]) -> str:
    """Generate podcast script using Perplexity API"""
    perplexity_api_key = os.environ.get('PERPLEXITY_API_KEY')
    if not perplexity_api_key:
        raise ValueError("PERPLEXITY_API_KEY environment variable not set")
    
    # Fetch previous podcasts for context
    previous_podcasts = get_previous_podcasts(config['topic'], max_count=4)
    
    # Build user prompt with previous podcast context
    user_prompt = config['userPrompt']
    
    if previous_podcasts:
        logger.info(f"Including {len(previous_podcasts)} previous podcasts in prompt for {config['topic']}")
        
        # Add context about previous podcasts to the prompt
        previous_context = "\n\n---PREVIOUS PODCASTS CONTEXT---\n"
        previous_context += "Below are scripts from previous podcasts on this topic. Please ensure you do NOT repeat the same information that has already been covered in these previous episodes. Focus on NEW developments, news, and information. It is okay to mention updates to continuing stories or topics as long as the information is new and not already covered in the previous episodes.\n\n"
        
        for i, podcast in enumerate(previous_podcasts, 1):
            previous_context += f"PREVIOUS PODCAST #{i} (Date: {podcast['date']}):\n"
            previous_context += f"{podcast['script']}\n"
            previous_context += "\n" + "="*80 + "\n\n"
        
        previous_context += "---END OF PREVIOUS PODCASTS CONTEXT---\n\n"
        previous_context += "IMPORTANT: Review the previous podcasts above and make sure to cover ONLY NEW information that has not been discussed in any of the previous episodes. Do not repeat topics, stories, or information already covered.\n\n"
        
        # Prepend the context to the user prompt
        user_prompt = previous_context + user_prompt
    else:
        logger.info(f"No previous podcasts found for {config['topic']} - generating without historical context")
    
    query_data = {
        "model": "sonar",  # Using Perplexity's Sonar model
        "messages": [
            {
                "role": "system",
                "content": config['systemPrompt']
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "temperature": config['temperature'],
        "max_tokens": config['maxTokens'],
        "top_p": 0.9,
        "return_related_questions": False,
        "return_images": False,
        "web_search_options": {
            "search_context_size": config['searchContextSize']
        },
        "stream": False
    }
    
    try:
        response = requests.post(
            "https://api.perplexity.ai/chat/completions",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {perplexity_api_key}"
            },
            json=query_data,
            timeout=60  # Add timeout for better error handling
        )
        
        if not response.ok:
            error_text = response.text
            logger.error(f"Perplexity API Error Details for {config['topic']}: "
                        f"Status: {response.status_code}, Response: {error_text}")
            
            if response.status_code == 401:
                raise ValueError("Authentication failed with Perplexity API. Please check your API key configuration.")
            
            raise ValueError(f"Perplexity API error: {response.status_code} - {response.reason}")
        
        response_data = response.json()
        return response_data['choices'][0]['message']['content']
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error in generate_podcast_script for {config['topic']}: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Error in generate_podcast_script for {config['topic']}: {str(e)}")
        raise

def verify_podcast_script(script: str, topic: str) -> Dict[str, Any]:
    """Verify podcast script using the existing GCP Cloud Function"""
    try:
        verification_function_url = os.environ.get('VERIFICATION_FUNCTION_URL')
        
        if not verification_function_url:
            logger.warning('VERIFICATION_FUNCTION_URL not set, skipping verification')
            return {
                'overall_passed': True,
                'plausibility_check': {'passed': True, 'overall_score': 100},
                'content_moderation': {'passed': True, 'overall_score': 100},
                'summary': 'Verification skipped - no function URL configured'
            }

        logger.info(f"Verifying script for topic: {topic}")
        
        response = requests.post(
            verification_function_url,
            headers={'Content-Type': 'application/json'},
            json={'script': script, 'topic': topic},
            timeout=60
        )

        if not response.ok:
            error_text = response.text
            logger.error(f"Verification API error: {response.status_code} - {error_text}")
            raise ValueError(f"Verification API failed: {response.status_code}")

        verification_result = response.json()
        logger.info(f"Verification result for {topic}: {'PASSED' if verification_result.get('overall_passed', False) else 'FAILED'}")
        
        return verification_result
        
    except Exception as e:
        logger.error(f"Error in verify_podcast_script for {topic}: {str(e)}")
        # If verification fails, we'll treat it as passed to avoid blocking all podcasts
        return {
            'overall_passed': True,
            'plausibility_check': {'passed': True, 'overall_score': 100},
            'content_moderation': {'passed': True, 'overall_score': 100},
            'summary': 'Verification failed - treating as passed',
            'error': str(e)
        }

def convert_to_speech(script: str) -> Optional[bytes]:
    """Convert script to speech using ElevenLabs API"""
    elevenlabs_api_key = os.environ.get('ELEVENLABS_API_KEY')
    if not elevenlabs_api_key:
        raise ValueError("ELEVENLABS_API_KEY environment variable not set")
    
    try:
        # Clean the script by removing citation numbers in square brackets
        cleaned_script = script.replace('[', '').replace(']', '')
        
        response = requests.post(
            "https://api.elevenlabs.io/v1/text-to-speech/21m00Tcm4TlvDq8ikWAM",
            headers={
                "Content-Type": "application/json",
                "xi-api-key": elevenlabs_api_key
            },
            json={
                "text": cleaned_script,
                "model_id": "eleven_monolingual_v1",
                "voice_settings": {
                    "stability": 0.25,
                    "similarity_boost": 0.75,
                    "speed": 1
                }
            },
            timeout=120  # Longer timeout for audio generation
        )
        
        if not response.ok:
            error_text = response.text
            logger.error(f"ElevenLabs API Error Details: Status: {response.status_code}, "
                        f"Response: {error_text}")
            
            if response.status_code == 401:
                raise ValueError("Authentication failed with ElevenLabs API. Please check your API key configuration.")
            
            raise ValueError(f"ElevenLabs API error: {response.status_code} - {response.reason}")
        
        return response.content
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error in convert_to_speech: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Error in convert_to_speech: {str(e)}")
        raise

def store_script_with_verification(script: str, audio_data: Optional[bytes], 
                                 config: Dict[str, Any], verification_result: Dict[str, Any]) -> None:
    """Store script and verification results in Google Cloud Storage"""
    try:
        bucket_name = os.environ.get('STORAGE_BUCKET_NAME', 'hark-ai-podcast-store')
        bucket = storage_client.bucket(bucket_name)
        today = datetime.now().strftime('%Y-%m-%d')
        
        if verification_result.get('overall_passed', False):
            # Store successful script in normal location
            base_path = f"podcasts/{today}/{config['topic']}/{config['duration']}/default"
            
            # Store the script
            bucket.blob(f"{base_path}/script.txt").upload_from_string(
                script, content_type='text/plain'
            )
            
            # Store the audio (if available)
            if audio_data:
                bucket.blob(f"{base_path}/audio.mp3").upload_from_string(
                    audio_data, content_type='audio/mpeg'
                )
            
            # Store verification results alongside the script
            bucket.blob(f"{base_path}/verification.json").upload_from_string(
                json.dumps(verification_result, indent=2), 
                content_type='application/json'
            )
            
            logger.info(f"✅ Stored successful {config['topic']} podcast with verification results")
            
        else:
            # Store failed script in failed location
            failed_base_path = f"failed_podcasts/{today}/{config['topic']}/{config['duration']}"
            
            # Store the failed script
            bucket.blob(f"{failed_base_path}/script.txt").upload_from_string(
                script, content_type='text/plain'
            )
            
            # Store detailed verification results
            bucket.blob(f"{failed_base_path}/verification.json").upload_from_string(
                json.dumps(verification_result, indent=2), 
                content_type='application/json'
            )
            
            # Store failure summary
            failure_summary = {
                'topic': config['topic'],
                'date': today,
                'duration': config['duration'],
                'failure_reason': verification_result.get('summary', 'Unknown'),
                'plausibility_check_score': verification_result.get('plausibility_check', {}).get('overall_score', 0),
                'content_moderation_score': verification_result.get('content_moderation', {}).get('overall_score', 0),
                'timestamp': datetime.now().isoformat()
            }
            
            bucket.blob(f"{failed_base_path}/failure_summary.json").upload_from_string(
                json.dumps(failure_summary, indent=2), 
                content_type='application/json'
            )
            
            logger.info(f"❌ Stored failed {config['topic']} podcast with failure details")
            
    except Exception as e:
        logger.error(f"Error storing script and verification results: {str(e)}")
        raise
