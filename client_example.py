#!/usr/bin/env python3
"""
Simple Client Example for Rate Limiter Service
Demonstrates how to integrate with the rate limiter service
"""

import requests
import time
import json
from typing import Dict, Optional, Tuple

class RateLimiterClient:
    """Client for interacting with the Rate Limiter Service"""
    
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url
        self.session = requests.Session()
    
    def check_rate_limit(self, identifier: str, endpoint: str = "default") -> Tuple[bool, Optional[Dict]]:
        """
        Check if a request is allowed based on rate limiting
        
        Args:
            identifier: User ID, API key, or other identifier
            endpoint: API endpoint being accessed
            
        Returns:
            Tuple of (allowed: bool, rate_limit_info: Dict or None)
        """
        try:
            response = self.session.post(
                f"{self.base_url}/allowRequest",
                json={
                    "identifier": identifier,
                    "endpoint": endpoint
                },
                timeout=5
            )
            
            if response.status_code == 200:
                data = response.json()
                return data['allowed'], data['rate_limit_info']
            else:
                print(f"Rate limit check failed: {response.status_code}")
                return False, None
                
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return False, None
    
    def set_rate_limit_config(self, identifier: str, rate_limit: int, burst_size: int, refill_rate: int) -> bool:
        """
        Set custom rate limit configuration for an identifier
        
        Args:
            identifier: User ID or API key
            rate_limit: Requests per minute
            burst_size: Maximum burst capacity
            refill_rate: Tokens refilled per minute
            
        Returns:
            True if successful, False otherwise
        """
        try:
            response = self.session.post(
                f"{self.base_url}/config",
                json={
                    "identifier": identifier,
                    "rate_limit": rate_limit,
                    "burst_size": burst_size,
                    "refill_rate": refill_rate
                },
                timeout=5
            )
            
            if response.status_code == 200:
                print(f"✅ Rate limit configuration set for {identifier}")
                return True
            else:
                print(f"❌ Failed to set configuration: {response.status_code}")
                return False
                
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return False
    
    def get_rate_limit_config(self, identifier: str) -> Optional[Dict]:
        """
        Get current rate limit configuration for an identifier
        
        Args:
            identifier: User ID or API key
            
        Returns:
            Configuration dict or None if failed
        """
        try:
            response = self.session.get(
                f"{self.base_url}/config/{identifier}",
                timeout=5
            )
            
            if response.status_code == 200:
                return response.json()['config']
            else:
                print(f"Failed to get configuration: {response.status_code}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None
    
    def get_bucket_status(self, identifier: str, endpoint: str) -> Optional[Dict]:
        """
        Get current bucket status for an identifier and endpoint
        
        Args:
            identifier: User ID or API key
            endpoint: API endpoint
            
        Returns:
            Status dict or None if failed
        """
        try:
            response = self.session.get(
                f"{self.base_url}/status/{identifier}/{endpoint}",
                timeout=5
            )
            
            if response.status_code == 200:
                return response.json()['status']
            else:
                print(f"Failed to get status: {response.status_code}")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None

def demo_basic_usage():
    """Demonstrate basic rate limiting usage"""
    print("🚀 Rate Limiter Client - Basic Usage Demo")
    print("=" * 50)
    
    client = RateLimiterClient()
    
    # Test basic rate limiting
    print("\n1. Testing Basic Rate Limiting")
    print("-" * 30)
    
    for i in range(5):
        allowed, info = client.check_rate_limit("demo_user", "demo_api")
        
        if allowed:
            print(f"✅ Request {i+1}: Allowed (Tokens: {info['remaining_tokens']})")
        else:
            print(f"🚫 Request {i+1}: Rate Limited")
        
        time.sleep(0.5)  # Small delay between requests

def demo_custom_configuration():
    """Demonstrate custom rate limit configuration"""
    print("\n\n2. Testing Custom Configuration")
    print("-" * 30)
    
    client = RateLimiterClient()
    
    # Set custom configuration for premium user
    success = client.set_rate_limit_config(
        identifier="premium_user",
        rate_limit=200,      # 200 requests per minute
        burst_size=400,      # 400 burst capacity
        refill_rate=200      # 200 tokens per minute
    )
    
    if success:
        # Get the configuration
        config = client.get_rate_limit_config("premium_user")
        if config:
            print(f"✅ Premium user configuration:")
            print(f"   Rate Limit: {config['rate_limit']} requests/minute")
            print(f"   Burst Size: {config['burst_size']}")
            print(f"   Refill Rate: {config['refill_rate']} tokens/minute")
        
        # Test with the new configuration
        print(f"\n   Testing premium user rate limits...")
        for i in range(10):
            allowed, info = client.check_rate_limit("premium_user", "premium_api")
            if allowed:
                print(f"   ✅ Request {i+1}: Allowed (Tokens: {info['remaining_tokens']})")
            else:
                print(f"   🚫 Request {i+1}: Rate Limited")
            time.sleep(0.1)

def demo_burst_handling():
    """Demonstrate burst handling capabilities"""
    print("\n\n3. Testing Burst Handling")
    print("-" * 30)
    
    client = RateLimiterClient()
    
    # Set configuration for burst testing
    client.set_rate_limit_config(
        identifier="burst_user",
        rate_limit=10,       # 10 requests per minute
        burst_size=20,       # 20 burst capacity
        refill_rate=10       # 10 tokens per minute
    )
    
    print("   Testing burst of 25 requests (should allow 20, then rate limit)...")
    
    allowed_count = 0
    rate_limited_count = 0
    
    for i in range(25):
        allowed, info = client.check_rate_limit("burst_user", "burst_api")
        
        if allowed:
            allowed_count += 1
            if i < 5 or i > 15:  # Show first and last few
                print(f"   ✅ Request {i+1}: Allowed (Tokens: {info['remaining_tokens']})")
            elif i == 5:
                print(f"   ... (showing first 5 and last 5 requests)")
        else:
            rate_limited_count += 1
            if i < 5 or i > 15:
                print(f"   🚫 Request {i+1}: Rate Limited")
    
    print(f"\n   📊 Burst Test Results:")
    print(f"      Allowed: {allowed_count}")
    print(f"      Rate Limited: {rate_limited_count}")
    print(f"      Success Rate: {(allowed_count/25)*100:.1f}%")

def demo_status_monitoring():
    """Demonstrate status monitoring capabilities"""
    print("\n\n4. Testing Status Monitoring")
    print("-" * 30)
    
    client = RateLimiterClient()
    
    # Make some requests first
    for i in range(3):
        client.check_rate_limit("monitor_user", "monitor_api")
        time.sleep(0.1)
    
    # Check bucket status
    status = client.get_bucket_status("monitor_user", "monitor_api")
    
    if status:
        print(f"✅ Bucket Status for monitor_user:monitor_api")
        print(f"   Current Tokens: {status['current_tokens']}")
        print(f"   Max Tokens: {status['max_tokens']}")
        print(f"   Rate Limit: {status['rate_limit']} requests/minute")
        print(f"   Refill Rate: {status['refill_rate']} tokens/minute")
        print(f"   Last Refill: {status['last_refill']}")
        if status['next_refill']:
            print(f"   Next Refill: {status['next_refill']}")
    else:
        print("❌ Failed to get bucket status")

def demo_integration_pattern():
    """Demonstrate integration pattern for real applications"""
    print("\n\n5. Integration Pattern Example")
    print("-" * 30)
    
    client = RateLimiterClient()
    
    def make_api_call(user_id: str, endpoint: str, api_url: str):
        """
        Example of how to integrate rate limiting with actual API calls
        """
        # Check rate limit first
        allowed, info = client.check_rate_limit(user_id, endpoint)
        
        if not allowed:
            print(f"🚫 Rate limited for {user_id}:{endpoint}")
            if info:
                reset_time = info.get('reset_time')
                if reset_time:
                    wait_time = int(reset_time - time.time())
                    print(f"   Wait {wait_time} seconds before retrying")
            return None
        
        # Rate limit check passed, make the actual API call
        try:
            print(f"✅ Rate limit check passed for {user_id}:{endpoint}")
            print(f"   Remaining tokens: {info['remaining_tokens']}")
            
            # Simulate API call
            print(f"   Making API call to: {api_url}")
            time.sleep(0.1)  # Simulate API processing time
            
            # Return mock response
            return {
                "success": True,
                "data": f"API response for {user_id}",
                "rate_limit_info": info
            }
            
        except Exception as e:
            print(f"❌ API call failed: {e}")
            return None
    
    # Test the integration pattern
    print("   Testing integration pattern...")
    
    # First call - should succeed
    result1 = make_api_call("integration_user", "integration_api", "https://api.example.com/data")
    
    # Second call - should also succeed
    result2 = make_api_call("integration_user", "integration_api", "https://api.example.com/data")
    
    # Check status after calls
    status = client.get_bucket_status("integration_user", "integration_api")
    if status:
        print(f"\n   📊 Status after API calls:")
        print(f"      Current Tokens: {status['current_tokens']}")
        print(f"      Remaining Capacity: {status['max_tokens'] - status['current_tokens']}")

def main():
    """Main demo function"""
    print("🎯 Rate Limiter Service - Client Integration Demo")
    print("=" * 60)
    print("This demo shows how to integrate the rate limiter service")
    print("with your applications using the provided client class.")
    print("=" * 60)
    
    try:
        # Run all demos
        demo_basic_usage()
        demo_custom_configuration()
        demo_burst_handling()
        demo_status_monitoring()
        demo_integration_pattern()
        
        print("\n\n🎉 Demo completed successfully!")
        print("=" * 60)
        print("You can now use the RateLimiterClient class to integrate")
        print("rate limiting into your own applications.")
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Demo interrupted by user")
    except Exception as e:
        print(f"\n\n❌ Demo failed with error: {e}")
        print("Make sure the rate limiter service is running on localhost:5000")

if __name__ == "__main__":
    main()
