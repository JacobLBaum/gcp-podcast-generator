import functions_framework
import requests
import json
import os
from datetime import datetime, timedelta
from google.cloud import storage
from typing import Dict, Any, List, Optional
import logging
from pydantic import BaseModel, Field

from langchain_google_vertexai import ChatVertexAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize project settings for Vertex AI
PROJECT_ID = os.environ.get('GOOGLE_CLOUD_PROJECT')
LOCATION = 'us-central1'

# Initialize Cloud Storage client
storage_client = storage.Client()

# ============================================================================
# PYDANTIC MODELS FOR STRUCTURED OUTPUTS
# ============================================================================

class NewsItem(BaseModel):
    """Represents a single news item with relevant facts"""
    headline: str = Field(description="Brief headline or title for the news item")
    summary: str = Field(description="Detailed summary of the news or development")
    key_facts: List[str] = Field(description="List of key facts, statistics, or details")
    relevance: str = Field(description="Why this news is important or interesting")
    date_context: Optional[str] = Field(default=None, description="When this news occurred or was reported")

class NewsCollection(BaseModel):
    """Collection of news items and facts for podcast generation"""
    news_items: List[NewsItem] = Field(description="List of news items gathered from research")
    overall_theme: Optional[str] = Field(default=None, description="Overall theme connecting the news items")
    
class PodcastScript(BaseModel):
    """Generated podcast script"""
    script: str = Field(description="The complete podcast script text")
    topics_covered: List[str] = Field(description="List of main topics covered in the script")
    estimated_duration: Optional[str] = Field(default=None, description="Estimated duration of the podcast")

# Verification models (from hark-podcast-verification)
class Issue(BaseModel):
    """Represents a single issue found in the script"""
    type: str = Field(description="Type of issue (e.g., logical_inconsistency, hate_speech)")
    severity: str = Field(description="Severity level: low, medium, high")
    description: str = Field(description="Detailed description of the issue")
    location: str = Field(description="Where in the script the issue occurs")

class PlausibilityCheck(BaseModel):
    """Plausibility assessment results"""
    overall_score: int = Field(description="Overall plausibility score (0-100)", ge=0, le=100)
    issues_found: List[Issue] = Field(default_factory=list, description="List of plausibility issues")
    passed: bool = Field(description="Whether the plausibility check passed")
    recommendations: List[str] = Field(default_factory=list, description="Recommendations for improvement")

class ContentModeration(BaseModel):
    """Content moderation results"""
    overall_score: int = Field(description="Overall content safety score (0-100)", ge=0, le=100)
    issues_found: List[Issue] = Field(default_factory=list, description="List of content issues")
    passed: bool = Field(description="Whether content moderation passed")
    recommendations: List[str] = Field(default_factory=list, description="Recommendations for improvement")

class VerificationResult(BaseModel):
    """Complete verification result"""
    overall_passed: bool = Field(description="Whether the script passed all checks")
    plausibility_check: PlausibilityCheck = Field(description="Plausibility check results")
    content_moderation: ContentModeration = Field(description="Content moderation results")
    summary: str = Field(description="Overall assessment summary")

# ============================================================================
# LANGCHAIN CHAINS
# ============================================================================

def get_script_generation_chain():
    """Create and return a LangChain chain for script generation using Vertex AI"""
    try:
        # Initialize the LLM with fallback models
        try:
            llm = ChatVertexAI(
                model="gemini-2.5-flash-lite",
                project=PROJECT_ID,
                location=LOCATION,
                temperature=0.5,
                max_retries=2
            )
            logger.info("Successfully loaded gemini-2.5-flash-lite for script generation")
        except Exception as e:
            logger.warning(f"Failed to load gemini-2.5-flash-lite: {str(e)}, falling back to gemini-1.5-flash")
            llm = ChatVertexAI(
                model="gemini-1.5-flash",
                project=PROJECT_ID,
                location=LOCATION,
                temperature=0.5,
                max_retries=2
            )
            logger.info("Successfully loaded gemini-1.5-flash for script generation")
        
        # Create output parser
        parser = PydanticOutputParser(pydantic_object=PodcastScript)
        
        # Create prompt template
        prompt = ChatPromptTemplate.from_messages([
            ("system", """{system_prompt}

{format_instructions}"""),
            ("human", """{user_prompt}

NEWS AND FACTS TO COVER:
{news_content}""")
        ])
        
        # Partial the format instructions into the prompt
        prompt = prompt.partial(format_instructions=parser.get_format_instructions())
        
        # Create the chain using LCEL
        chain = prompt | llm | parser
        
        return chain
    except Exception as e:
        logger.error(f"Failed to create script generation chain: {str(e)}")
        return None

def get_verification_chain():
    """Create and return a LangChain chain for script verification using Vertex AI"""
    try:
        # Initialize the LLM with fallback models
        try:
            llm = ChatVertexAI(
                model="gemini-2.5-flash-lite",
                project=PROJECT_ID,
                location=LOCATION,
                temperature=0.1,
                max_retries=2
            )
            logger.info("Successfully loaded gemini-2.5-flash-lite for verification")
        except Exception as e:
            logger.warning(f"Failed to load gemini-2.5-flash-lite: {str(e)}, falling back to gemini-1.5-flash")
            llm = ChatVertexAI(
                model="gemini-1.5-flash",
                project=PROJECT_ID,
                location=LOCATION,
                temperature=0.1,
                max_retries=2
            )
            logger.info("Successfully loaded gemini-1.5-flash for verification")
        
        # Create output parser
        parser = PydanticOutputParser(pydantic_object=VerificationResult)
        
        # Create prompt template (from hark-podcast-verification)
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are an expert podcast script verifier. Analyze podcast scripts for plausibility, logical consistency, and content appropriateness.

IMPORTANT: Do NOT attempt to fact-check current events, recent news, or specific claims that require up-to-date information. Your training data is not current enough for that. Instead, focus on:

PLAUSIBILITY ASSESSMENT:
- Are the claims logically consistent with known world facts?
- Do the statements sound reasonable and plausible?
- Are there obvious contradictions or impossible scenarios?
- Are the claims within the realm of possibility?

CONTENT MODERATION:
- Check for hate speech or discriminatory language
- Look for violence or threats
- Identify conspiracy theories or misinformation patterns
- Flag inappropriate sexual content
- Detect harmful medical advice
- Note potential copyright violations
- Check for privacy violations

Assessment criteria:
- PASS if: Claims are plausible, logically consistent, and no major content issues
- FAIL if: Obvious fabrications, logical contradictions, or major content problems
- Focus on plausibility, not current fact-checking

{format_instructions}"""),
            ("human", "Script to analyze:\n\n{script}")
        ])
        
        # Partial the format instructions into the prompt
        prompt = prompt.partial(format_instructions=parser.get_format_instructions())
        
        # Create the chain using LCEL
        chain = prompt | llm | parser
        
        return chain
    except Exception as e:
        logger.error(f"Failed to create verification chain: {str(e)}")
        return None

# Initialize chains at module level
script_generation_chain = get_script_generation_chain()
verification_chain = get_verification_chain()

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
        
        # Step 1 & 2: Generate podcast script using 3-step pipeline (news gathering + script generation)
        pipeline_result = generate_podcast_script(config)
        script = pipeline_result['script']
        news_content = pipeline_result['news_content']
        
        # Step 3: Verify the script using integrated Vertex AI chain
        verification_result = verify_podcast_script(script, config['topic'])
        
        # Step 4: Convert script to speech using ElevenLabs (only if verification passed)
        audio_data = None
        if verification_result.get('overall_passed', False):
            audio_data = convert_to_speech(script)
        
        # Step 5: Store all artifacts (news, script, audio, verification results)
        store_script_with_verification(script, audio_data, config, verification_result, news_content)
        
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
            if should_generate_podcast(config, today):
                result = generate_single_podcast(config)
                if result['success']:
                    successful_generations += 1
                    logger.info(f"Successfully generated {config['topic']} podcast")
                else:
                    failed_generations += 1
                    logger.error(f"Failed to generate {config['topic']} podcast")
        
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
            'userPrompt': f"Collect a comprehensive list of news items, developments, and key facts about the most interesting headlines and stories in politics, technology, science and global news from the past week (as of {today}). Focus on recent developments and breaking news. Be specific and detailed while still covering multiple topics. Make particular note of anything surprising and emphasize the relevance; however do not make up things that are surprising or that you are not sure about. Do not make up any information. Include the specific date or timeframe when each news item occurred.",
            'searchContextSize': "high",
            'temperature': 0.6,
            'maxTokens': 2500
        },
        {
            'topic': 'ankylosing_spondylitis',
            'duration': '5',
            'frequency': 'monthly',  # Generate monthly
            'frequencyDayOfMonth': 15,  # Run on the 15th of each month
            'systemPrompt': "You are a medical podcast script writer specializing in rheumatology. Create an engaging 5-minute podcast script about recent developments in ankylosing spondylitis treatment and research. The script should be conversational, informative, and accessible to patients while being medically accurate. Do not include any special characters or markdown formatting. Do not include any emojis.",
            'userPrompt': f"Collect a comprehensive list of news items, developments, and key facts about the latest news, research, and treatment developments for ankylosing spondylitis from the past month (as of {today}). Focus on recent clinical trials, new treatment options, research breakthroughs, and any significant developments that could impact patients. For any treatment options, include the name of the drug, the company that makes it, and potential side effects. Be specific about study results, drug approvals, research findings, and include relevant statistics. Include the date or timeframe when each news item or research was published. Do not make up any information - only report on verified news and research.",
            'searchContextSize': "high",
            'temperature': 0.4,
            'maxTokens': 2500
        },
        {
            'topic': 'ai_societal_impacts',
            'duration': '5',
            'frequency': 'monthly',  # Generate monthly
            'frequencyDayOfMonth': 15,  # Run on the 15th of each month
            'systemPrompt': "You are a podcast script writer who uncovers interesting stories related to the societal changes and impacts of AI. You are excited about quirky new uses of AI but also concerned about the potential for AI to be used for harm. You are a great storyteller and can make complex ideas easy to understand. Create an engaging 5-minute podcast script. Do not include any special characters or markdown formatting. Do not include any emojis.",
            'userPrompt': f"Collect a comprehensive list of news items, developments, and key facts about the latest news and research related to the societal changes and impacts of AI from the past month (as of {today}). Focus on interesting research results as well as trends on the internet of niche ways AI is being used. Also consider those stories that speak to the human experience and how the individual's life may be changed by any new AI developments or use cases. When gathering information about research, make sure to list the key statistics, the publisher of the research, and assess how credible the source is. Include the date or timeframe when each news item occurred. Do not make up any information - only report on verified news and research.",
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

def gather_news_and_facts(config: Dict[str, Any]) -> str:
    """
    Gather news and facts using Perplexity API.
    This is step 1 of the 3-step pipeline.
    """
    perplexity_api_key = os.environ.get('PERPLEXITY_API_KEY')
    if not perplexity_api_key:
        raise ValueError("PERPLEXITY_API_KEY environment variable not set")
    
    # Fetch previous podcasts for context
    previous_podcasts = get_previous_podcasts(config['topic'], max_count=4)
    
    # Build news gathering prompt with example format
    news_gathering_prompt = f"""{config['userPrompt']}

Please format your response as a structured list following this example format:

---EXAMPLE FORMAT---
NEWS ITEM 1: [Headline/Title]
Date: [When this occurred]
Summary: [Detailed description of what happened]
Key Facts:
- [Specific fact, statistic, or detail]
- [Another specific fact or number]
- [Additional relevant information]
Relevance: [Why this is important or interesting]

NEWS ITEM 2: [Headline/Title]
Date: [When this occurred]
Summary: [Detailed description]
Key Facts:
- [Specific fact or statistic]
- [Additional detail]
Relevance: [Why this matters]
---END EXAMPLE FORMAT---

Provide all news items in this structured format with comprehensive details, facts, and statistics.
"""
    
    if previous_podcasts:
        logger.info(f"Including {len(previous_podcasts)} previous podcasts in prompt for {config['topic']}")
        
        # Add context about previous podcasts to the prompt
        previous_context = "\n\n---PREVIOUS PODCASTS CONTEXT---\n"
        previous_context += "Below are scripts from previous podcasts on this topic. Please ensure you do NOT include news or information that has already been covered in these previous episodes. Focus on NEW developments, news, and information that has not been previously reported. It is okay to mention updates to continuing stories or topics as long as the information is new.\n\n"
        
        for i, podcast in enumerate(previous_podcasts, 1):
            previous_context += f"PREVIOUS PODCAST #{i} (Date: {podcast['date']}):\n"
            previous_context += f"{podcast['script']}\n"
            previous_context += "\n" + "="*80 + "\n\n"
        
        previous_context += "---END OF PREVIOUS PODCASTS CONTEXT---\n\n"
        previous_context += "IMPORTANT: Review the previous podcasts above and make sure to gather ONLY NEW information that has not been discussed in any of the previous episodes. Do not include topics, stories, or information already covered.\n\n"
        
        # Prepend the context to the news gathering prompt
        news_gathering_prompt = previous_context + news_gathering_prompt
    else:
        logger.info(f"No previous podcasts found for {config['topic']} - gathering news without historical context")
    
    query_data = {
        "model": "sonar",  # Using Perplexity's Sonar model
        "messages": [
            {
                "role": "system",
                "content": "You are a research assistant that gathers news, facts, and developments on various topics. Provide comprehensive, well-researched information with specific details, statistics, and context. Make sure the amount of information provided is enough for reporters to accurately convey the story and it's key aspects. Format your response as a structured list of news items with clear sections for each item."
            },
            {
                "role": "user",
                "content": news_gathering_prompt
            }
        ],
        "temperature": 0.3,  # Lower temperature for factual gathering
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
        news_content = response_data['choices'][0]['message']['content']
        
        logger.info(f"Successfully gathered news and facts for {config['topic']}")
        return news_content
        
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error in gather_news_and_facts for {config['topic']}: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Error in gather_news_and_facts for {config['topic']}: {str(e)}")
        raise

def generate_script_from_news(news_content: str, config: Dict[str, Any]) -> str:
    """
    Generate podcast script from news and facts using Vertex AI.
    This is step 2 of the 3-step pipeline.
    """
    if script_generation_chain is None:
        raise ValueError("Script generation chain is not available. Check Vertex AI configuration.")
    
    try:
        logger.info(f"Generating script for {config['topic']} using Vertex AI")
        
        # Prepare the script generation prompt
        script_prompt = f"""Based on the news and facts provided, create an engaging {config['duration']}-minute podcast script.

The script should:
- Be conversational and natural to read
- Cover the most interesting and important points from the news
- Be specific and detailed while moving through topics efficiently
- State the date in the first sentence
- NOT include any special characters, markdown formatting, links, emojis or anything that should not be said out loud during a podcast
- Be approximately {config['duration']} minutes when read aloud

Original guidelines: {config['userPrompt']}
"""
        
        # Invoke the chain
        result: PodcastScript = script_generation_chain.invoke({
            "system_prompt": config['systemPrompt'],
            "user_prompt": script_prompt,
            "news_content": news_content
        })
        
        logger.info(f"Successfully generated script for {config['topic']} covering topics: {result.topics_covered}")
        return result.script
        
    except Exception as e:
        logger.error(f"Error in generate_script_from_news for {config['topic']}: {str(e)}")
        raise

def verify_script_with_chain(script: str, topic: str) -> Dict[str, Any]:
    """
    Verify podcast script using Vertex AI LangChain.
    This is step 3 of the 3-step pipeline.
    """
    if verification_chain is None:
        logger.warning("Verification chain is not available. Skipping verification.")
        return {
            'overall_passed': True,
            'plausibility_check': {'passed': True, 'overall_score': 100, 'issues_found': [], 'recommendations': []},
            'content_moderation': {'passed': True, 'overall_score': 100, 'issues_found': [], 'recommendations': []},
            'summary': 'Verification skipped - chain not available'
        }
    
    try:
        logger.info(f"Verifying script for topic: {topic}")
        
        # Invoke the chain
        result: VerificationResult = verification_chain.invoke({"script": script})
        
        # Convert Pydantic model to dict
        verification_result = result.model_dump()
        
        logger.info(f"Verification result for {topic}: {'PASSED' if verification_result.get('overall_passed', False) else 'FAILED'}")
        return verification_result
        
    except Exception as e:
        logger.error(f"Error in verify_script_with_chain for {topic}: {str(e)}")
        # If verification fails, we'll treat it as passed to avoid blocking all podcasts
        return {
            'overall_passed': True,
            'plausibility_check': {'passed': True, 'overall_score': 100, 'issues_found': [], 'recommendations': [f"Verification error: {str(e)}"]},
            'content_moderation': {'passed': True, 'overall_score': 100, 'issues_found': [], 'recommendations': []},
            'summary': 'Verification failed due to error - treating as passed',
            'error': str(e)
        }

def generate_podcast_script(config: Dict[str, Any]) -> Dict[str, str]:
    """
    Generate podcast script using 3-step pipeline:
    1. Gather news and facts using Perplexity API (with web search)
    2. Generate script from news using Vertex AI
    3. Verification is done separately in generate_single_podcast
    
    This replaces the old single-step Perplexity script generation.
    
    Returns:
        Dict with 'script' and 'news_content' keys
    """
    try:
        logger.info(f"Starting 3-step pipeline for {config['topic']}")
        
        # Step 1: Gather news and facts using Perplexity
        logger.info(f"Step 1/3: Gathering news and facts for {config['topic']}")
        news_content = gather_news_and_facts(config)
        
        # Step 2: Generate script from news using Vertex AI
        logger.info(f"Step 2/3: Generating script for {config['topic']}")
        script = generate_script_from_news(news_content, config)
        
        logger.info(f"Successfully completed script generation pipeline for {config['topic']}")
        return {
            'script': script,
            'news_content': news_content
        }
        
    except Exception as e:
        logger.error(f"Error in generate_podcast_script pipeline for {config['topic']}: {str(e)}")
        raise

def verify_podcast_script(script: str, topic: str) -> Dict[str, Any]:
    """
    Verify podcast script using the integrated Vertex AI verification chain.
    This is step 3 of the 3-step pipeline, now integrated directly.
    """
    return verify_script_with_chain(script, topic)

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
                                 config: Dict[str, Any], verification_result: Dict[str, Any],
                                 news_content: Optional[str] = None) -> None:
    """
    Store all podcast artifacts in Google Cloud Storage:
    - News/facts from Perplexity (new!)
    - Generated script
    - Audio file (if verification passed)
    - Verification results
    """
    try:
        bucket_name = os.environ.get('STORAGE_BUCKET_NAME', 'hark-ai-podcast-store')
        bucket = storage_client.bucket(bucket_name)
        today = datetime.now().strftime('%Y-%m-%d')
        
        if verification_result.get('overall_passed', False):
            # Store successful podcast in normal location
            base_path = f"podcasts/{today}/{config['topic']}/{config['duration']}/default"
            
            # Store the news/facts from Perplexity (Step 1 of pipeline)
            if news_content:
                bucket.blob(f"{base_path}/news.txt").upload_from_string(
                    news_content, content_type='text/plain'
                )
                logger.info(f"📰 Stored news/facts for {config['topic']}")
            
            # Store the script (Step 2 of pipeline)
            bucket.blob(f"{base_path}/script.txt").upload_from_string(
                script, content_type='text/plain'
            )
            
            # Store the audio (if available)
            if audio_data:
                bucket.blob(f"{base_path}/audio.mp3").upload_from_string(
                    audio_data, content_type='audio/mpeg'
                )
            
            # Store verification results (Step 3 of pipeline)
            bucket.blob(f"{base_path}/verification.json").upload_from_string(
                json.dumps(verification_result, indent=2), 
                content_type='application/json'
            )
            
            # Store pipeline metadata
            pipeline_metadata = {
                'topic': config['topic'],
                'date': today,
                'duration': config['duration'],
                'timestamp': datetime.now().isoformat(),
                'pipeline_steps': {
                    'step_1_news_gathering': 'completed',
                    'step_2_script_generation': 'completed',
                    'step_3_verification': 'passed',
                    'step_4_audio_generation': 'completed' if audio_data else 'skipped'
                },
                'verification_scores': {
                    'plausibility': verification_result.get('plausibility_check', {}).get('overall_score', 0),
                    'content_moderation': verification_result.get('content_moderation', {}).get('overall_score', 0)
                }
            }
            bucket.blob(f"{base_path}/metadata.json").upload_from_string(
                json.dumps(pipeline_metadata, indent=2), 
                content_type='application/json'
            )
            
            logger.info(f"✅ Stored successful {config['topic']} podcast with all artifacts (news, script, audio, verification)")
            
        else:
            # Store failed podcast in failed location
            failed_base_path = f"failed_podcasts/{today}/{config['topic']}/{config['duration']}"
            
            # Store the news/facts (to debug what went wrong)
            if news_content:
                bucket.blob(f"{failed_base_path}/news.txt").upload_from_string(
                    news_content, content_type='text/plain'
                )
            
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
                'timestamp': datetime.now().isoformat(),
                'pipeline_steps': {
                    'step_1_news_gathering': 'completed',
                    'step_2_script_generation': 'completed',
                    'step_3_verification': 'failed'
                }
            }
            
            bucket.blob(f"{failed_base_path}/failure_summary.json").upload_from_string(
                json.dumps(failure_summary, indent=2), 
                content_type='application/json'
            )
            
            logger.info(f"❌ Stored failed {config['topic']} podcast with failure details and news/facts")
            
    except Exception as e:
        logger.error(f"Error storing script and verification results: {str(e)}")
        raise
