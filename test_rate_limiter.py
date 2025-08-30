#!/usr/bin/env python3
"""
Test script for the Rate Limiter Service
This script demonstrates various rate limiting scenarios and configurations
"""

import requests
import time
import json
import threading
from concurrent.futures import ThreadPoolExecutor
import statistics

# Configuration
BASE_URL = "http://localhost:5000"
TEST_USER = "test_user_123"
TEST_ENDPOINT = "test_api_v1"

class RateLimiterTester:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
    
    def health_check(self):
        """Check if the service is healthy"""
        try:
            response = self.session.get(f"{self.base_url}/health")
            if response.status_code == 200:
                data = response.json()
                print(f"✅ Health Check: {data['status']}")
                print(f"   Redis: {data['redis']}")
                return True
            else:
                print(f"❌ Health Check Failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Health Check Error: {e}")
            return False
    
    def test_basic_rate_limiting(self, user_id: str, endpoint: str, num_requests: int = 10):
        """Test basic rate limiting functionality"""
        print(f"\n🧪 Testing Basic Rate Limiting for {user_id}:{endpoint}")
        print("=" * 60)
        
        allowed_count = 0
        rate_limited_count = 0
        response_times = []
        
        for i in range(num_requests):
            start_time = time.time()
            
            try:
                response = self.session.post(
                    f"{self.base_url}/allowRequest",
                    json={
                        "identifier": user_id,
                        "endpoint": endpoint
                    },
                    timeout=5
                )
                
                response_time = time.time() - start_time
                response_times.append(response_time)
                
                if response.status_code == 200:
                    data = response.json()
                    if data['allowed']:
                        allowed_count += 1
                        print(f"✅ Request {i+1}: Allowed (Tokens: {data['rate_limit_info']['remaining_tokens']})")
                    else:
                        rate_limited_count += 1
                        print(f"🚫 Request {i+1}: Rate Limited")
                else:
                    print(f"❌ Request {i+1}: Error {response.status_code}")
                    
            except Exception as e:
                print(f"❌ Request {i+1}: Exception - {e}")
        
        # Summary
        print(f"\n📊 Summary:")
        print(f"   Total Requests: {num_requests}")
        print(f"   Allowed: {allowed_count}")
        print(f"   Rate Limited: {rate_limited_count}")
        print(f"   Success Rate: {(allowed_count/num_requests)*100:.1f}%")
        print(f"   Avg Response Time: {statistics.mean(response_times):.3f}s")
        print(f"   Min Response Time: {min(response_times):.3f}s")
        print(f"   Max Response Time: {max(response_times):.3f}s")
    
    def test_burst_handling(self, user_id: str, endpoint: str, burst_size: int = 50):
        """Test burst handling capabilities"""
        print(f"\n💥 Testing Burst Handling for {user_id}:{endpoint}")
        print("=" * 60)
        
        # First, set a custom configuration for burst testing
        config_response = self.session.post(
            f"{self.base_url}/config",
            json={
                "identifier": user_id,
                "rate_limit": 10,      # 10 requests per minute
                "burst_size": burst_size,  # Allow bursts up to burst_size
                "refill_rate": 10      # Refill 10 tokens per minute
            }
        )
        
        if config_response.status_code == 200:
            print(f"✅ Configuration set for burst testing")
        else:
            print(f"❌ Failed to set configuration: {config_response.status_code}")
            return
        
        # Wait a moment for configuration to take effect
        time.sleep(1)
        
        # Test burst requests
        print(f"   Testing burst of {burst_size} requests...")
        
        allowed_count = 0
        rate_limited_count = 0
        
        for i in range(burst_size):
            try:
                response = self.session.post(
                    f"{self.base_url}/allowRequest",
                    json={
                        "identifier": user_id,
                        "endpoint": endpoint
                    },
                    timeout=5
                )
                
                if response.status_code == 200:
                    data = response.json()
                    if data['allowed']:
                        allowed_count += 1
                        if i < 5 or i > burst_size - 5:  # Show first and last few
                            print(f"   ✅ Request {i+1}: Allowed (Tokens: {data['rate_limit_info']['remaining_tokens']})")
                        elif i == 5:
                            print(f"   ... (showing first 5 and last 5 requests)")
                    else:
                        rate_limited_count += 1
                        print(f"   🚫 Request {i+1}: Rate Limited")
                else:
                    print(f"   ❌ Request {i+1}: Error {response.status_code}")
                    
            except Exception as e:
                print(f"   ❌ Request {i+1}: Exception - {e}")
        
        print(f"\n📊 Burst Test Summary:")
        print(f"   Burst Size: {burst_size}")
        print(f"   Allowed: {allowed_count}")
        print(f"   Rate Limited: {rate_limited_count}")
        print(f"   Burst Success Rate: {(allowed_count/burst_size)*100:.1f}%")
    
    def test_refill_behavior(self, user_id: str, endpoint: str):
        """Test token refill behavior over time"""
        print(f"\n⏰ Testing Token Refill Behavior for {user_id}:{endpoint}")
        print("=" * 60)
        
        # Set a configuration with slow refill
        config_response = self.session.post(
            f"{self.base_url}/config",
            json={
                "identifier": user_id,
                "rate_limit": 2,       # 2 requests per minute
                "burst_size": 5,       # 5 burst capacity
                "refill_rate": 2       # Refill 2 tokens per minute
            }
        )
        
        if config_response.status_code != 200:
            print(f"❌ Failed to set configuration")
            return
        
        print("✅ Configuration set for refill testing")
        print("   Rate: 2 requests/minute, Burst: 5, Refill: 2 tokens/minute")
        
        # Consume all tokens
        print("\n   Consuming all available tokens...")
        for i in range(5):
            response = self.session.post(
                f"{self.base_url}/allowRequest",
                json={
                    "identifier": user_id,
                    "endpoint": endpoint
                }
            )
            
            if response.status_code == 200:
                data = response.json()
                if data['allowed']:
                    print(f"   ✅ Consumed token {i+1} (Remaining: {data['rate_limit_info']['remaining_tokens']})")
                else:
                    print(f"   🚫 Token {i+1}: Rate Limited")
            else:
                print(f"   ❌ Error consuming token {i+1}")
        
        # Check status
        status_response = self.session.get(f"{self.base_url}/status/{user_id}/{endpoint}")
        if status_response.status_code == 200:
            status = status_response.json()['status']
            print(f"\n   📊 Current Status:")
            print(f"      Current Tokens: {status['current_tokens']}")
            print(f"      Max Tokens: {status['max_tokens']}")
            print(f"      Last Refill: {status['last_refill']}")
            print(f"      Next Refill: {status['next_refill']}")
        
        # Wait and test refill
        print(f"\n   ⏳ Waiting 35 seconds for token refill...")
        time.sleep(35)
        
        # Test if tokens were refilled
        print(f"   🔄 Testing token refill...")
        response = self.session.post(
            f"{self.base_url}/allowRequest",
            json={
                "identifier": user_id,
                "endpoint": endpoint
            }
        )
        
        if response.status_code == 200:
            data = response.json()
            if data['allowed']:
                print(f"   ✅ Refill successful! (Remaining: {data['rate_limit_info']['remaining_tokens']})")
            else:
                print(f"   🚫 Still rate limited after refill")
        else:
            print(f"   ❌ Error testing refill")
    
    def test_concurrent_requests(self, user_id: str, endpoint: str, num_threads: int = 10, requests_per_thread: int = 5):
        """Test rate limiting under concurrent load"""
        print(f"\n🔄 Testing Concurrent Requests for {user_id}:{endpoint}")
        print("=" * 60)
        print(f"   Threads: {num_threads}, Requests per thread: {requests_per_thread}")
        
        results = {
            'allowed': 0,
            'rate_limited': 0,
            'errors': 0,
            'response_times': []
        }
        
        def make_requests(thread_id):
            thread_results = {'allowed': 0, 'rate_limited': 0, 'errors': 0}
            
            for i in range(requests_per_thread):
                start_time = time.time()
                
                try:
                    response = self.session.post(
                        f"{self.base_url}/allowRequest",
                        json={
                            "identifier": user_id,
                            "endpoint": endpoint
                        },
                        timeout=5
                    )
                    
                    response_time = time.time() - start_time
                    results['response_times'].append(response_time)
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data['allowed']:
                            thread_results['allowed'] += 1
                        else:
                            thread_results['rate_limited'] += 1
                    else:
                        thread_results['errors'] += 1
                        
                except Exception as e:
                    thread_results['errors'] += 1
                
                # Small delay between requests in same thread
                time.sleep(0.1)
            
            return thread_results
        
        # Execute concurrent requests
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            futures = [executor.submit(make_requests, i) for i in range(num_threads)]
            
            for future in futures:
                thread_result = future.result()
                results['allowed'] += thread_result['allowed']
                results['rate_limited'] += thread_result['rate_limited']
                results['errors'] += thread_result['errors']
        
        total_requests = num_threads * requests_per_thread
        
        print(f"\n📊 Concurrent Test Summary:")
        print(f"   Total Requests: {total_requests}")
        print(f"   Allowed: {results['allowed']}")
        print(f"   Rate Limited: {results['rate_limited']}")
        print(f"   Errors: {results['errors']}")
        print(f"   Success Rate: {(results['allowed']/total_requests)*100:.1f}%")
        
        if results['response_times']:
            print(f"   Avg Response Time: {statistics.mean(results['response_times']):.3f}s")
            print(f"   Min Response Time: {min(results['response_times']):.3f}s")
            print(f"   Max Response Time: {max(results['response_times']):.3f}s")
    
    def test_configuration_management(self):
        """Test configuration management endpoints"""
        print(f"\n⚙️  Testing Configuration Management")
        print("=" * 60)
        
        test_user = "config_test_user"
        
        # Test setting configuration
        print(f"   Setting configuration for {test_user}...")
        config_response = self.session.post(
            f"{self.base_url}/config",
            json={
                "identifier": test_user,
                "rate_limit": 75,
                "burst_size": 150,
                "refill_rate": 75
            }
        )
        
        if config_response.status_code == 200:
            print(f"   ✅ Configuration set successfully")
        else:
            print(f"   ❌ Failed to set configuration: {config_response.status_code}")
            return
        
        # Test getting configuration
        print(f"   Retrieving configuration for {test_user}...")
        get_config_response = self.session.get(f"{self.base_url}/config/{test_user}")
        
        if get_config_response.status_code == 200:
            config = get_config_response.json()['config']
            print(f"   ✅ Configuration retrieved:")
            print(f"      Rate Limit: {config['rate_limit']}")
            print(f"      Burst Size: {config['burst_size']}")
            print(f"      Refill Rate: {config['refill_rate']}")
        else:
            print(f"   ❌ Failed to get configuration: {get_config_response.status_code}")
    
    def test_service_statistics(self):
        """Test service statistics endpoint"""
        print(f"\n📊 Testing Service Statistics")
        print("=" * 60)
        
        stats_response = self.session.get(f"{self.base_url}/stats")
        
        if stats_response.status_code == 200:
            stats = stats_response.json()
            print(f"   ✅ Service Statistics:")
            print(f"      Service: {stats['service']}")
            print(f"      Redis Connected: {stats['redis']['connected']}")
            print(f"      Default Rate Limit: {stats['default_config']['rate_limit']}")
            print(f"      Default Burst Size: {stats['default_config']['burst_size']}")
            print(f"      Default Refill Rate: {stats['default_config']['refill_rate']}")
        else:
            print(f"   ❌ Failed to get statistics: {stats_response.status_code}")
    
    def run_all_tests(self):
        """Run all test scenarios"""
        print("🚀 Rate Limiter Service - Comprehensive Test Suite")
        print("=" * 80)
        
        # Health check first
        if not self.health_check():
            print("❌ Service is not healthy. Please start the service first.")
            return
        
        # Run all tests
        self.test_basic_rate_limiting(TEST_USER, TEST_ENDPOINT, 15)
        self.test_burst_handling(f"{TEST_USER}_burst", f"{TEST_ENDPOINT}_burst", 30)
        self.test_refill_behavior(f"{TEST_USER}_refill", f"{TEST_ENDPOINT}_refill")
        self.test_concurrent_requests(f"{TEST_USER}_concurrent", f"{TEST_ENDPOINT}_concurrent", 8, 6)
        self.test_configuration_management()
        self.test_service_statistics()
        
        print(f"\n🎉 All tests completed!")
        print("=" * 80)

def main():
    """Main function to run tests"""
    tester = RateLimiterTester(BASE_URL)
    
    try:
        tester.run_all_tests()
    except KeyboardInterrupt:
        print(f"\n⏹️  Testing interrupted by user")
    except Exception as e:
        print(f"\n❌ Testing failed with error: {e}")

if __name__ == "__main__":
    main()
