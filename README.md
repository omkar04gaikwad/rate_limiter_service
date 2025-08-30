# Rate Limiter Service

A high-performance, scalable rate limiting service built with Flask and Redis, implementing the **Token Bucket Algorithm** in API Gateway style.

## 🚀 **Features**

- **Token Bucket Algorithm**: Efficient rate limiting with burst handling
- **Redis Backend**: Fast, persistent storage with TTL support
- **API Gateway Style**: RESTful API endpoints for integration
- **Configurable Limits**: Per-identifier rate limit configuration
- **Real-time Monitoring**: Live bucket status and statistics
- **Docker Support**: Easy deployment with Docker Compose
- **Health Checks**: Built-in health monitoring
- **Rate Limit Headers**: Standard HTTP rate limit headers

## 🏗️ **Architecture**

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│   Client    │───▶│ Rate Limiter │───▶│   Redis     │
└─────────────┘    │   Service    │    │  (Storage)  │
                   └──────────────┘    └─────────────┘
                            │
                            ▼
                   ┌──────────────┐
                   │ Token Bucket │
                   │  Algorithm   │
                   └──────────────┘
```

## 🔧 **Token Bucket Algorithm**

The service implements a **token bucket algorithm** where:

- **Bucket Capacity**: Maximum tokens (burst size)
- **Refill Rate**: Tokens added per minute
- **Token Consumption**: One token per request
- **Burst Handling**: Allows short bursts above rate limit
- **Fair Distribution**: Smooths out traffic spikes

### **Algorithm Flow**
1. **Check Tokens**: Verify available tokens in bucket
2. **Refill Tokens**: Add tokens based on time elapsed
3. **Consume Token**: Remove one token for request
4. **Update Bucket**: Store new token count and timestamp

## 📡 **API Endpoints**

### **1. Rate Limiting Check**
```http
POST /allowRequest
Content-Type: application/json

{
  "identifier": "user123",
  "endpoint": "api_v1"
}
```

**Response (Allowed):**
```json
{
  "allowed": true,
  "identifier": "user123",
  "endpoint": "api_v1",
  "timestamp": "2024-01-15T10:30:00Z",
  "rate_limit_info": {
    "allowed": true,
    "remaining_tokens": 99,
    "rate_limit": 100,
    "burst_size": 200,
    "refill_rate": 100,
    "reset_time": 1705312200
  }
}
```

**Response (Rate Limited):**
```json
{
  "allowed": false,
  "identifier": "user123",
  "endpoint": "api_v1",
  "timestamp": "2024-01-15T10:30:00Z",
  "rate_limit_info": {
    "allowed": false,
    "remaining_tokens": 0,
    "rate_limit": 100,
    "burst_size": 200,
    "refill_rate": 100,
    "reset_time": 1705312200
  }
}
```

### **2. Configuration Management**
```http
POST /config
Content-Type: application/json

{
  "identifier": "user123",
  "rate_limit": 150,
  "burst_size": 300,
  "refill_rate": 150
}
```

### **3. Status Monitoring**
```http
GET /status/user123/api_v1
```

**Response:**
```json
{
  "status": {
    "identifier": "user123",
    "endpoint": "api_v1",
    "current_tokens": 95,
    "max_tokens": 300,
    "rate_limit": 150,
    "refill_rate": 150,
    "last_refill": "1705312200",
    "next_refill": "1705312260"
  },
  "timestamp": "2024-01-15T10:30:00Z"
}
```

### **4. Health Check**
```http
GET /health
```

### **5. Service Statistics**
```http
GET /stats
```

## 🚀 **Quick Start**

### **Option 1: Docker Compose (Recommended)**

```bash
# Clone and navigate to project
cd rate_limiter_service

# Start services
docker-compose up -d

# Check status
docker-compose ps

# View logs
docker-compose logs -f rate-limiter
```

**Services Available:**
- **Rate Limiter**: http://localhost:5000
- **Redis**: localhost:6379
- **Redis Commander**: http://localhost:8081

### **Option 2: Local Development**

```bash
# Install dependencies
pip install -r requirements.txt

# Start Redis (if not running)
redis-server

# Set environment variables
export REDIS_HOST=localhost
export REDIS_PORT=6379

# Run service
python app.py
```

## 🧪 **Testing the Service**

### **1. Health Check**
```bash
curl http://localhost:5000/health
```

### **2. Rate Limiting Test**
```bash
# Test rate limiting
curl -X POST http://localhost:5000/allowRequest \
  -H "Content-Type: application/json" \
  -d '{"identifier": "test_user", "endpoint": "test_api"}'
```

### **3. Configuration Test**
```bash
# Set custom rate limit
curl -X POST http://localhost:5000/config \
  -H "Content-Type: application/json" \
  -d '{
    "identifier": "premium_user",
    "rate_limit": 500,
    "burst_size": 1000,
    "refill_rate": 500
  }'
```

### **4. Status Check**
```bash
# Check bucket status
curl http://localhost:5000/status/test_user/test_api
```

### **5. Load Testing**
```bash
# Test with multiple requests
for i in {1..150}; do
  curl -X POST http://localhost:5000/allowRequest \
    -H "Content-Type: application/json" \
    -d '{"identifier": "load_test", "endpoint": "api"}'
  echo "Request $i"
done
```

## ⚙️ **Configuration**

### **Environment Variables**

| Variable | Default | Description |
|----------|---------|-------------|
| `REDIS_HOST` | `localhost` | Redis server hostname |
| `REDIS_PORT` | `6379` | Redis server port |
| `REDIS_DB` | `0` | Redis database number |
| `REDIS_PASSWORD` | `None` | Redis password |
| `DEFAULT_RATE_LIMIT` | `100` | Default requests per minute |
| `DEFAULT_BURST_SIZE` | `200` | Default burst capacity |
| `DEFAULT_REFILL_RATE` | `100` | Default tokens per minute |
| `PORT` | `5000` | Service port |
| `FLASK_ENV` | `production` | Flask environment |

### **Rate Limit Configuration**

```python
# Example configuration
config = {
    "identifier": "api_user",
    "rate_limit": 100,      # 100 requests per minute
    "burst_size": 200,      # Allow bursts up to 200
    "refill_rate": 100      # Refill 100 tokens per minute
}
```

## 🔌 **Integration Examples**

### **1. Python Client**
```python
import requests

def check_rate_limit(user_id, endpoint):
    response = requests.post('http://localhost:5000/allowRequest', json={
        'identifier': user_id,
        'endpoint': endpoint
    })
    
    if response.status_code == 200:
        data = response.json()
        return data['allowed'], data['rate_limit_info']
    else:
        return False, None

# Usage
allowed, info = check_rate_limit('user123', 'api_v1')
if allowed:
    print("Request allowed")
else:
    print("Rate limited")
```

### **2. JavaScript/Node.js Client**
```javascript
async function checkRateLimit(userId, endpoint) {
    try {
        const response = await fetch('http://localhost:5000/allowRequest', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({
                identifier: userId,
                endpoint: endpoint
            })
        });
        
        const data = await response.json();
        return {
            allowed: data.allowed,
            info: data.rate_limit_info
        };
    } catch (error) {
        console.error('Rate limit check failed:', error);
        return { allowed: false, info: null };
    }
}

// Usage
const { allowed, info } = await checkRateLimit('user123', 'api_v1');
```

### **3. cURL Integration**
```bash
#!/bin/bash

# Check rate limit before making API call
rate_limit_response=$(curl -s -X POST http://localhost:5000/allowRequest \
  -H "Content-Type: application/json" \
  -d "{\"identifier\": \"$USER_ID\", \"endpoint\": \"api_v1\"}")

allowed=$(echo $rate_limit_response | jq -r '.allowed')

if [ "$allowed" = "true" ]; then
    echo "Rate limit check passed, making API call..."
    # Make your actual API call here
    curl -X GET "https://api.example.com/data"
else
    echo "Rate limited, please try again later"
fi
```

## 📊 **Monitoring & Metrics**

### **Redis Commander**
Access Redis Commander at http://localhost:8081 to:
- View Redis keys and values
- Monitor rate limit buckets
- Debug configuration issues
- Analyze token consumption patterns

### **Health Endpoint**
```bash
curl http://localhost:5000/health
```

### **Statistics Endpoint**
```bash
curl http://localhost:5000/stats
```

## 🔒 **Security Considerations**

- **Input Validation**: All inputs are validated and sanitized
- **Rate Limit Headers**: Standard HTTP headers for client awareness
- **Error Handling**: Generic error messages to prevent information leakage
- **Redis Security**: Configure Redis with authentication in production
- **Network Security**: Use HTTPS and proper firewall rules

## 🚀 **Production Deployment**

### **1. Environment Setup**
```bash
# Production environment variables
export FLASK_ENV=production
export REDIS_PASSWORD=your_secure_password
export DEFAULT_RATE_LIMIT=1000
export DEFAULT_BURST_SIZE=2000
export DEFAULT_REFILL_RATE=1000
```

### **2. Gunicorn Deployment**
```bash
# Install gunicorn
pip install gunicorn

# Run with gunicorn
gunicorn -w 4 -b 0.0.0.0:5000 app:app
```

### **3. Docker Production**
```bash
# Build production image
docker build -t rate-limiter:prod .

# Run production container
docker run -d \
  -p 5000:5000 \
  -e FLASK_ENV=production \
  -e REDIS_HOST=your-redis-host \
  -e REDIS_PASSWORD=your-password \
  rate-limiter:prod
```

## 🧪 **Testing & Development**

### **Unit Tests**
```bash
# Run tests (when implemented)
python -m pytest tests/
```

### **Load Testing**
```bash
# Install Apache Bench
sudo apt-get install apache2-utils

# Test with 1000 requests, 100 concurrent
ab -n 1000 -c 100 -p test_data.json \
  -T application/json \
  http://localhost:5000/allowRequest
```

### **Redis Testing**
```bash
# Connect to Redis
redis-cli

# View rate limit keys
KEYS "rate_limit:*"

# Check specific bucket
GET "rate_limit:user123:api_v1"
```

## 📚 **API Reference**

### **Rate Limiting Headers**
- `X-RateLimit-Limit`: Maximum requests per time window
- `X-RateLimit-Remaining`: Remaining requests in current window
- `X-RateLimit-Reset`: Time when the rate limit resets
- `Retry-After`: Seconds to wait before retrying

### **HTTP Status Codes**
- `200`: Request allowed
- `400`: Bad request (missing identifier)
- `429`: Too many requests (rate limited)
- `500`: Internal server error

## 🔧 **Troubleshooting**

### **Common Issues**

1. **Redis Connection Failed**
   - Check Redis server status
   - Verify host/port configuration
   - Check firewall settings

2. **Rate Limiting Not Working**
   - Verify Redis connection
   - Check configuration values
   - Monitor Redis keys

3. **High Memory Usage**
   - Check Redis memory usage
   - Monitor key expiration
   - Adjust TTL settings

### **Debug Mode**
```bash
# Enable debug logging
export FLASK_ENV=development
export LOG_LEVEL=DEBUG

# Run with debug
python app.py
```

## 🤝 **Contributing**

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests
5. Submit a pull request

## 📄 **License**

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 **Support**

- **Issues**: Create an issue on GitHub
- **Documentation**: Check this README and inline code comments
- **Community**: Join our discussions and Q&A sessions

---

**Built with ❤️ using Flask, Redis, and the Token Bucket Algorithm**
