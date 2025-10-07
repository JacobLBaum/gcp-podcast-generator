#!/usr/bin/env python3
"""
Local testing script for the GCP Podcast Generator
Run this to test the function locally before deploying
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
    os.environ['PERPLEXITY_API_KEY'] = 'test-key'
    os.environ['ELEVENLABS_API_KEY'] = 'test-key'
    os.environ['VERIFICATION_FUNCTION_URL'] = 'https://test-verification-url.com'
    os.environ['STORAGE_BUCKET_NAME'] = 'test-bucket'
    os.environ['GOOGLE_CLOUD_PROJECT'] = 'test-project'
    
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
    
    # Mock request object with JSON body
    request = Mock()
    request.method = 'POST'
    request.path = '/'
    
    # Test with topic only
    print("\n  📝 Test 1: Manual generation with topic only (weekly_news)")
    request.get_json = Mock(return_value={'topic': 'weekly_news'})
    
    # Set environment variables for testing
    os.environ['PERPLEXITY_API_KEY'] = 'test-key'
    os.environ['ELEVENLABS_API_KEY'] = 'test-key'
    os.environ['VERIFICATION_FUNCTION_URL'] = 'https://test-verification-url.com'
    os.environ['STORAGE_BUCKET_NAME'] = 'test-bucket'
    os.environ['GOOGLE_CLOUD_PROJECT'] = 'test-project'
    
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

if __name__ == "__main__":
    print("🚀 Starting local tests for GCP Podcast Generator")
    print("=" * 50)
    
    test_cors_options()
    test_topics_api()
    test_manual_generation()
    test_not_found()
    # Note: We skip the scheduled generation test as it requires real API keys
    
    print("\n" + "=" * 50)
    print("✅ Local tests completed!")
    print("\n📝 Note: To test with real API calls, set your actual API keys in the environment variables.")
