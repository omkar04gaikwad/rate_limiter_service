from flask import Flask, request, jsonify, Response
import redis
import time
import json
import uuid
from datetime import datetime, timedelta
from functools import wraps
import logging
from typing import Dict, Optional, Tuple
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Redis configuration
REDIS_HOST = os.getenv('REDIS_HOST', 'localhost')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))
REDIS_DB = int(os.getenv('REDIS_DB', 0))
REDIS_PASSWORD = os.getenv('REDIS_PASSWORD', None)

# Rate limiter configuration
DEFAULT_RATE_LIMIT = int(os.getenv('DEFAULT_RATE_LIMIT', 100))  # requests per minute
DEFAULT_BURST_SIZE = int(os.getenv('DEFAULT_BURST_SIZE', 200))  # burst capacity
DEFAULT_REFILL_RATE = int(os.getenv('DEFAULT_REFILL_RATE', 100))  # tokens per minute

# Initialize Redis connection
try:
    redis_client = redis.Redis(
        host=REDIS_HOST,
        port=REDIS_PORT,
        db=REDIS_DB,
        password=REDIS_PASSWORD,
        decode_responses=True,
        socket_connect_timeout=5,
        socket_timeout=5
    )
    # Test connection
    redis_client.ping()
    logger.info("✅ Redis connection established")
except Exception as e:
    logger.error(f"❌ Redis connection failed: {e}")
    redis_client = None

class TokenBucketRateLimiter:
    """Token Bucket Algorithm Implementation for Rate Limiting"""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.default_rate_limit = DEFAULT_RATE_LIMIT
        self.default_burst_size = DEFAULT_BURST_SIZE
        self.default_refill_rate = DEFAULT_REFILL_RATE
    
    def _get_bucket_key(self, identifier: str, endpoint: str) -> str:
        """Generate Redis key for token bucket"""
        return f"rate_limit:{identifier}:{endpoint}"
    
    def _get_last_refill_key(self, identifier: str, endpoint: str) -> str:
        """Generate Redis key for last refill timestamp"""
        return f"last_refill:{identifier}:{endpoint}"
    
    def _get_config_key(self, identifier: str) -> str:
        """Generate Redis key for rate limit configuration"""
        return f"config:{identifier}"
    
    def set_rate_limit_config(self, identifier: str, rate_limit: int, burst_size: int, refill_rate: int) -> bool:
        """Set rate limit configuration for an identifier"""
        try:
            config = {
                'rate_limit': rate_limit,
                'burst_size': burst_size,
                'refill_rate': refill_rate,
                'updated_at': time.time()
            }
            self.redis.setex(
                self._get_config_key(identifier),
                3600,  # 1 hour TTL
                json.dumps(config)
            )
            logger.info(f"Rate limit config set for {identifier}: {config}")
            return True
        except Exception as e:
            logger.error(f"Failed to set rate limit config: {e}")
            return False
    
    def get_rate_limit_config(self, identifier: str) -> Dict:
        """Get rate limit configuration for an identifier"""
        try:
            config_data = self.redis.get(self._get_config_key(identifier))
            if config_data:
                return json.loads(config_data)
            else:
                # Return default configuration
                return {
                    'rate_limit': self.default_rate_limit,
                    'burst_size': self.default_burst_size,
                    'refill_rate': self.default_refill_rate
                }
        except Exception as e:
            logger.error(f"Failed to get rate limit config: {e}")
            return {
                'rate_limit': self.default_rate_limit,
                'burst_size': self.default_burst_size,
                'refill_rate': self.default_refill_rate
            }
    
    def refill_tokens(self, identifier: str, endpoint: str) -> int:
        """Refill tokens based on time elapsed since last refill"""
        try:
            last_refill_key = self._get_last_refill_key(identifier, endpoint)
            bucket_key = self._get_bucket_key(identifier, endpoint)
            
            # Get current time and last refill time
            current_time = time.time()
            last_refill = self.redis.get(last_refill_key)
            
            if last_refill is None:
                # First request, initialize bucket
                last_refill = current_time
                self.redis.set(last_refill_key, current_time)
                return self.get_rate_limit_config(identifier)['burst_size']
            
            last_refill = float(last_refill)
            config = self.get_rate_limit_config(identifier)
            
            # Calculate time elapsed and tokens to add
            time_elapsed = current_time - last_refill
            tokens_to_add = int((time_elapsed / 60) * config['refill_rate'])
            
            # Get current token count
            current_tokens = int(self.redis.get(bucket_key) or 0)
            
            # Refill tokens (don't exceed burst size)
            new_tokens = min(current_tokens + tokens_to_add, config['burst_size'])
            
            # Update bucket and last refill time
            self.redis.setex(bucket_key, 3600, new_tokens)
            self.redis.set(last_refill_key, current_time)
            
            return new_tokens
            
        except Exception as e:
            logger.error(f"Failed to refill tokens: {e}")
            return 0
    
    def consume_token(self, identifier: str, endpoint: str) -> Tuple[bool, int, Dict]:
        """Consume a token and return whether request is allowed"""
        try:
            if not self.redis:
                logger.warning("Redis not available, allowing request")
                return True, 0, {}
            
            # Refill tokens first
            available_tokens = self.refill_tokens(identifier, endpoint)
            
            if available_tokens > 0:
                # Consume one token
                bucket_key = self._get_bucket_key(identifier, endpoint)
                new_tokens = available_tokens - 1
                self.redis.setex(bucket_key, 3600, new_tokens)
                
                # Get configuration for response
                config = self.get_rate_limit_config(identifier)
                
                response_data = {
                    'allowed': True,
                    'remaining_tokens': new_tokens,
                    'rate_limit': config['rate_limit'],
                    'burst_size': config['burst_size'],
                    'refill_rate': config['refill_rate'],
                    'reset_time': time.time() + (60 / config['refill_rate']) * (config['burst_size'] - new_tokens)
                }
                
                logger.info(f"Token consumed for {identifier}:{endpoint}, remaining: {new_tokens}")
                return True, new_tokens, response_data
            else:
                # No tokens available
                config = self.get_rate_limit_config(identifier)
                response_data = {
                    'allowed': False,
                    'remaining_tokens': 0,
                    'rate_limit': config['rate_limit'],
                    'burst_size': config['burst_size'],
                    'refill_rate': config['refill_rate'],
                    'reset_time': time.time() + (60 / config['refill_rate']) * config['burst_size']
                }
                
                logger.warning(f"Rate limit exceeded for {identifier}:{endpoint}")
                return False, 0, response_data
                
        except Exception as e:
            logger.error(f"Failed to consume token: {e}")
            return True, 0, {}  # Allow request on error
    
    def get_bucket_status(self, identifier: str, endpoint: str) -> Dict:
        """Get current bucket status"""
        try:
            bucket_key = self._get_bucket_key(identifier, endpoint)
            last_refill_key = self._get_last_refill_key(identifier, endpoint)
            
            current_tokens = int(self.redis.get(bucket_key) or 0)
            last_refill = self.redis.get(last_refill_key)
            config = self.get_rate_limit_config(identifier)
            
            return {
                'identifier': identifier,
                'endpoint': endpoint,
                'current_tokens': current_tokens,
                'max_tokens': config['burst_size'],
                'rate_limit': config['rate_limit'],
                'refill_rate': config['refill_rate'],
                'last_refill': last_refill,
                'next_refill': time.time() + (60 / config['refill_rate']) if current_tokens < config['burst_size'] else None
            }
        except Exception as e:
            logger.error(f"Failed to get bucket status: {e}")
            return {}

# Initialize rate limiter
rate_limiter = TokenBucketRateLimiter(redis_client)

def rate_limit_decorator(identifier_key: str = 'user_id', endpoint: str = None):
    """Decorator for rate limiting endpoints"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            # Get identifier from request
            identifier = request.headers.get(identifier_key) or request.args.get(identifier_key) or 'anonymous'
            
            # Use function name as endpoint if not specified
            current_endpoint = endpoint or f.__name__
            
            # Check rate limit
            allowed, remaining_tokens, response_data = rate_limiter.consume_token(identifier, current_endpoint)
            
            if not allowed:
                # Rate limit exceeded
                response = jsonify({
                    'error': 'Rate limit exceeded',
                    'message': 'Too many requests, please try again later',
                    'rate_limit_info': response_data
                })
                response.status_code = 429  # Too Many Requests
                
                # Add rate limit headers
                response.headers['X-RateLimit-Limit'] = str(response_data['rate_limit'])
                response.headers['X-RateLimit-Remaining'] = str(response_data['remaining_tokens'])
                response.headers['X-RateLimit-Reset'] = str(int(response_data['reset_time']))
                response.headers['Retry-After'] = str(int(response_data['reset_time'] - time.time()))
                
                return response
            
            # Add rate limit headers to successful response
            response = f(*args, **kwargs)
            if isinstance(response, Response):
                response.headers['X-RateLimit-Limit'] = str(response_data['rate_limit'])
                response.headers['X-RateLimit-Remaining'] = str(response_data['remaining_tokens'])
                response.headers['X-RateLimit-Reset'] = str(int(response_data['reset_time']))
            
            return response
        return decorated_function
    return decorator

# API Routes

@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    redis_status = "connected" if redis_client and redis_client.ping() else "disconnected"
    
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'redis': redis_status,
        'service': 'rate-limiter-service'
    })

@app.route('/allowRequest', methods=['POST'])
def allow_request():
    """Main rate limiting endpoint - API Gateway style"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Request body is required'}), 400
        
        identifier = data.get('identifier')
        endpoint = data.get('endpoint', 'default')
        
        if not identifier:
            return jsonify({'error': 'identifier is required'}), 400
        
        # Check rate limit
        allowed, remaining_tokens, response_data = rate_limiter.consume_token(identifier, endpoint)
        
        response = jsonify({
            'allowed': allowed,
            'identifier': identifier,
            'endpoint': endpoint,
            'timestamp': datetime.utcnow().isoformat(),
            'rate_limit_info': response_data
        })
        
        # Add rate limit headers
        response.headers['X-RateLimit-Limit'] = str(response_data['rate_limit'])
        response.headers['X-RateLimit-Remaining'] = str(response_data['remaining_tokens'])
        response.headers['X-RateLimit-Reset'] = str(int(response_data['reset_time']))
        
        return response
        
    except Exception as e:
        logger.error(f"Error in allowRequest: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/config', methods=['POST'])
def set_rate_limit_config():
    """Set rate limit configuration for an identifier"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({'error': 'Request body is required'}), 400
        
        identifier = data.get('identifier')
        rate_limit = data.get('rate_limit', DEFAULT_RATE_LIMIT)
        burst_size = data.get('burst_size', DEFAULT_BURST_SIZE)
        refill_rate = data.get('refill_rate', DEFAULT_REFILL_RATE)
        
        if not identifier:
            return jsonify({'error': 'identifier is required'}), 400
        
        success = rate_limiter.set_rate_limit_config(identifier, rate_limit, burst_size, refill_rate)
        
        if success:
            return jsonify({
                'message': 'Rate limit configuration updated successfully',
                'identifier': identifier,
                'config': {
                    'rate_limit': rate_limit,
                    'burst_size': burst_size,
                    'refill_rate': refill_rate
                }
            })
        else:
            return jsonify({'error': 'Failed to update configuration'}), 500
            
    except Exception as e:
        logger.error(f"Error in set_rate_limit_config: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/config/<identifier>', methods=['GET'])
def get_rate_limit_config(identifier):
    """Get rate limit configuration for an identifier"""
    try:
        config = rate_limiter.get_rate_limit_config(identifier)
        
        return jsonify({
            'identifier': identifier,
            'config': config,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in get_rate_limit_config: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/status/<identifier>/<endpoint>', methods=['GET'])
def get_bucket_status(identifier, endpoint):
    """Get current bucket status for an identifier and endpoint"""
    try:
        status = rate_limiter.get_bucket_status(identifier, endpoint)
        
        if not status:
            return jsonify({'error': 'Status not available'}), 404
        
        return jsonify({
            'status': status,
            'timestamp': datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Error in get_bucket_status: {e}")
        return jsonify({'error': 'Internal server error'}), 500

@app.route('/test', methods=['GET'])
@rate_limit_decorator('user_id', 'test_endpoint')
def test_rate_limited_endpoint():
    """Test endpoint with rate limiting"""
    return jsonify({
        'message': 'This endpoint is rate limited',
        'timestamp': datetime.utcnow().isoformat(),
        'user_id': request.headers.get('user_id') or request.args.get('user_id') or 'anonymous'
    })

@app.route('/stats', methods=['GET'])
def get_service_stats():
    """Get service statistics"""
    try:
        # Get some basic Redis stats
        redis_info = {}
        if redis_client:
            try:
                redis_info = redis_client.info()
            except:
                redis_info = {'status': 'error'}
        
        return jsonify({
            'service': 'rate-limiter-service',
            'timestamp': datetime.utcnow().isoformat(),
            'redis': {
                'connected': bool(redis_client and redis_client.ping()),
                'info': redis_info
            },
            'default_config': {
                'rate_limit': DEFAULT_RATE_LIMIT,
                'burst_size': DEFAULT_BURST_SIZE,
                'refill_rate': DEFAULT_REFILL_RATE
            }
        })
        
    except Exception as e:
        logger.error(f"Error in get_service_stats: {e}")
        return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('FLASK_ENV') == 'development'
    
    app.run(host='0.0.0.0', port=port, debug=debug)
