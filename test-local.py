#!/usr/bin/env python3
"""
Local testing script for the GCP Podcast Generator
Run this to test the function locally before deploying

Tests the new 3-step pipeline:
1. Perplexity API - News/facts gathering
2. Vertex AI - Script generation
3. Vertex AI - Verification
"""

import os
import sys
import json
from unittest.mock import Mock

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the main function
from main import generate_podcasts

def test_scheduled_generation():
    """Test the scheduled generation endpoint"""
    print("🧪 Testing scheduled generation...")
    
    # Mock request object
    request = Mock()
    request.method = 'POST'
    request.path = '/'
    
    # Set environment variables for testing
    # Required for new pipeline:
    os.environ['PERPLEXITY_API_KEY'] = 'test-key'  # Step 1: News gathering
    os.environ['ELEVENLABS_API_KEY'] = 'test-key'  # Step 4: TTS
    os.environ['STORAGE_BUCKET_NAME'] = 'test-bucket'  # Storage
    os.environ['GOOGLE_CLOUD_PROJECT'] = 'test-project'  # Step 2 & 3: Vertex AI
    
    # Note: VERIFICATION_FUNCTION_URL is no longer needed (verification is integrated)
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"✅ Status: {status_code}")
        print(f"✅ Response: {response}")
        print(f"✅ Headers: {headers}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

def test_manual_generation():
    """Test manual podcast generation for a specific topic"""
    print("\n🧪 Testing manual podcast generation...")
    print("   Pipeline: Perplexity (news) → Vertex AI (script) → Vertex AI (verify) → ElevenLabs (audio)")
    
    # Mock request object with JSON body
    request = Mock()
    request.method = 'POST'
    request.path = '/'
    
    # Test with topic only
    print("\n  📝 Test 1: Manual generation with topic only (weekly_news)")
    request.get_json = Mock(return_value={'topic': 'weekly_news'})
    
    # Set environment variables for testing
    os.environ['PERPLEXITY_API_KEY'] = 'test-key'  # Step 1: News gathering
    os.environ['ELEVENLABS_API_KEY'] = 'test-key'  # Step 4: TTS
    os.environ['STORAGE_BUCKET_NAME'] = 'test-bucket'  # Storage
    os.environ['GOOGLE_CLOUD_PROJECT'] = 'test-project'  # Step 2 & 3: Vertex AI
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"  ✅ Status: {status_code}")
        print(f"  ✅ Response: {response}")
    except Exception as e:
        print(f"  ❌ Error: {str(e)}")
    
    # Test with topic and custom duration
    print("\n  📝 Test 2: Manual generation with topic and custom duration")
    request.get_json = Mock(return_value={'topic': 'ai_societal_impacts', 'duration': '10'})
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"  ✅ Status: {status_code}")
        print(f"  ✅ Response: {response}")
    except Exception as e:
        print(f"  ❌ Error: {str(e)}")
    
    # Test with invalid topic
    print("\n  📝 Test 3: Manual generation with invalid topic")
    request.get_json = Mock(return_value={'topic': 'invalid_topic'})
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"  ✅ Status: {status_code}")
        print(f"  ✅ Response: {response}")
        
        # Check that it returns 400 error
        if status_code == 400:
            print(f"  ✅ Correctly returned 400 error for invalid topic")
        else:
            print(f"  ⚠️  Expected 400 status, got {status_code}")
    except Exception as e:
        print(f"  ❌ Error: {str(e)}")

def test_topics_api():
    """Test the topics API endpoint"""
    print("\n🧪 Testing topics API...")
    
    # Mock request object
    request = Mock()
    request.method = 'GET'
    request.path = '/api/podcast-topics'
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"✅ Status: {status_code}")
        print(f"✅ Response: {response}")
        print(f"✅ Headers: {headers}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

def test_cors_options():
    """Test CORS preflight requests"""
    print("\n🧪 Testing CORS preflight...")
    
    # Mock request object
    request = Mock()
    request.method = 'OPTIONS'
    request.path = '/'
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"✅ Status: {status_code}")
        print(f"✅ Response: {response}")
        print(f"✅ Headers: {headers}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

def test_not_found():
    """Test 404 handling"""
    print("\n🧪 Testing 404 handling...")
    
    # Mock request object
    request = Mock()
    request.method = 'GET'
    request.path = '/unknown-endpoint'
    
    try:
        response, status_code, headers = generate_podcasts(request)
        print(f"✅ Status: {status_code}")
        print(f"✅ Response: {response}")
        print(f"✅ Headers: {headers}")
    except Exception as e:
        print(f"❌ Error: {str(e)}")

def print_pipeline_info():
    """Display information about the new pipeline"""
    print("\n📋 New 3-Step Pipeline Architecture:")
    print("-" * 50)
    print("Step 1: Perplexity API - Gather news and facts")
    print("        • Uses web search to find recent news")
    print("        • Includes previous podcast context")
    print("        • Returns structured news items")
    print("\nStep 2: Vertex AI - Generate podcast script")
    print("        • Takes news/facts as input")
    print("        • Creates conversational script")
    print("        • Uses Gemini models")
    print("\nStep 3: Vertex AI - Verify script")
    print("        • Integrated verification (no external call)")
    print("        • Checks plausibility and content safety")
    print("        • Uses Gemini models")
    print("\nStep 4: ElevenLabs - Generate audio")
    print("        • Only if verification passed")
    print("        • Text-to-speech conversion")
    print("\nStep 5: Cloud Storage - Save all artifacts")
    print("        • news.txt (NEW!)")
    print("        • script.txt")
    print("        • audio.mp3")
    print("        • verification.json")
    print("        • metadata.json (NEW!)")
    print("-" * 50)

def print_env_requirements():
    """Display required environment variables"""
    print("\n🔑 Required Environment Variables:")
    print("-" * 50)
    print("PERPLEXITY_API_KEY    - For news gathering (Step 1)")
    print("GOOGLE_CLOUD_PROJECT  - For Vertex AI (Steps 2 & 3)")
    print("ELEVENLABS_API_KEY    - For text-to-speech (Step 4)")
    print("STORAGE_BUCKET_NAME   - For saving artifacts (Step 5)")
    print("\n❌ No longer needed:")
    print("VERIFICATION_FUNCTION_URL - Verification is now integrated!")
    print("-" * 50)

if __name__ == "__main__":
    print("🚀 Starting local tests for GCP Podcast Generator")
    print("=" * 50)
    
    print_pipeline_info()
    print_env_requirements()
    
    print("\n" + "=" * 50)
    print("Running Tests...")
    print("=" * 50)
    
    test_cors_options()
    test_topics_api()
    test_manual_generation()
    test_not_found()
    # Note: We skip the scheduled generation test as it requires real API keys
    
    print("\n" + "=" * 50)
    print("✅ Local tests completed!")
    print("\n📝 Note: To test with real API calls:")
    print("   1. Set your actual API keys in environment variables")
    print("   2. Ensure Vertex AI API is enabled in your GCP project")
    print("   3. Run: python test-local.py")
    print("\n💡 For production testing, use the manual trigger endpoint:")
    print("   curl -X POST <your-cloud-function-url> \\")
    print("     -H 'Content-Type: application/json' \\")
    print("     -d '{\"topic\": \"weekly_news\", \"duration\": \"5\"}'")
    print("=" * 50)
