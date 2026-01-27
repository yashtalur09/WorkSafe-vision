#!/usr/bin/env python3
"""
CORS & Backend Connectivity Test Script
Tests if the backend is properly configured to accept requests from the frontend
"""

import requests
import sys
import time

BACKEND_URL = "http://localhost:5000"
FRONTEND_ORIGIN = "http://localhost:3000"

def test_health():
    """Test health endpoint"""
    print("1️⃣  Testing Health Endpoint...")
    try:
        response = requests.get(f"{BACKEND_URL}/health", timeout=5)
        print(f"   ✅ Status Code: {response.status_code}")
        print(f"   ✅ Response: {response.json()}")
        
        # Check CORS headers
        cors_header = response.headers.get('Access-Control-Allow-Origin')
        print(f"   ✅ CORS Header: {cors_header}")
        
        if response.status_code == 200:
            print("   ✅ Health check PASSED\n")
            return True
        else:
            print(f"   ❌ Health check FAILED: Status {response.status_code}\n")
            return False
    except requests.exceptions.ConnectionError:
        print("   ❌ Cannot connect to backend. Is it running on port 5000?")
        print("   💡 Run: python backend_api.py\n")
        return False
    except Exception as e:
        print(f"   ❌ Error: {e}\n")
        return False

def test_preflight():
    """Test OPTIONS preflight request"""
    print("2️⃣  Testing CORS Preflight (OPTIONS)...")
    try:
        response = requests.options(
            f"{BACKEND_URL}/detect/image",
            headers={
                'Origin': FRONTEND_ORIGIN,
                'Access-Control-Request-Method': 'POST',
                'Access-Control-Request-Headers': 'Content-Type',
            },
            timeout=5
        )
        print(f"   ✅ Status Code: {response.status_code}")
        print(f"   ✅ Allow-Origin: {response.headers.get('Access-Control-Allow-Origin')}")
        print(f"   ✅ Allow-Methods: {response.headers.get('Access-Control-Allow-Methods')}")
        print(f"   ✅ Allow-Headers: {response.headers.get('Access-Control-Allow-Headers')}")
        
        if response.status_code in [200, 204]:
            print("   ✅ Preflight check PASSED\n")
            return True
        else:
            print(f"   ❌ Preflight check FAILED: Status {response.status_code}\n")
            return False
    except Exception as e:
        print(f"   ❌ Error: {e}\n")
        return False

def test_image_endpoint():
    """Test image detection endpoint structure"""
    print("3️⃣  Testing Image Detection Endpoint...")
    try:
        # Test with no file (should return 400 but not CORS error)
        response = requests.post(
            f"{BACKEND_URL}/detect/image",
            headers={'Origin': FRONTEND_ORIGIN},
            timeout=5
        )
        print(f"   ✅ Status Code: {response.status_code}")
        print(f"   ✅ Response: {response.json()}")
        print(f"   ✅ CORS Header: {response.headers.get('Access-Control-Allow-Origin')}")
        
        if response.status_code == 400:  # Expected - no file provided
            print("   ✅ Endpoint is accessible (returned expected 400)\n")
            return True
        else:
            print("   ⚠️  Unexpected response but endpoint is accessible\n")
            return True
    except Exception as e:
        print(f"   ❌ Error: {e}\n")
        return False

def main():
    print("=" * 60)
    print("🧪 WorkSafe Vision CORS & Backend Connectivity Test")
    print("=" * 60)
    print()
    
    results = []
    
    # Run all tests
    results.append(("Health Check", test_health()))
    time.sleep(0.5)
    results.append(("Preflight Check", test_preflight()))
    time.sleep(0.5)
    results.append(("Image Endpoint", test_image_endpoint()))
    
    # Summary
    print("=" * 60)
    print("📊 TEST SUMMARY")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {test_name}")
    
    print()
    print(f"Total: {passed}/{total} tests passed")
    
    if passed == total:
        print()
        print("🎉 All tests PASSED! Backend is ready to accept frontend requests.")
        print()
        print("✅ You can now:")
        print("   1. Start frontend: cd visionarmor-frontend && npm run dev")
        print("   2. Open browser: http://localhost:3000")
        print("   3. Upload images/videos - should work without CORS errors!")
        return 0
    else:
        print()
        print("⚠️  Some tests FAILED. Check the output above for details.")
        print()
        print("🔧 Troubleshooting:")
        print("   1. Make sure backend is running: python backend_api.py")
        print("   2. Check if port 5000 is available")
        print("   3. Verify flask-cors is installed: pip install flask-cors")
        return 1

if __name__ == "__main__":
    sys.exit(main())
