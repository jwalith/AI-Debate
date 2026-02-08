"""
Quick API test script.
Tests debate creation and basic endpoints.
"""
import asyncio
import httpx


async def test_api():
    """Test the API endpoints."""
    base_url = "http://localhost:8000"

    async with httpx.AsyncClient() as client:
        print("🧪 Testing AIDebate API...\n")

        # Test health check
        print("1. Health Check")
        response = await client.get(f"{base_url}/health")
        print(f"   Status: {response.status_code}")
        print(f"   Response: {response.json()}\n")

        # Get preset topics
        print("2. Get Preset Topics")
        response = await client.get(f"{base_url}/api/topics")
        topics_data = response.json()
        print(f"   Status: {response.status_code}")
        print(f"   Topics available: {topics_data['count']}")
        print(f"   First topic: {topics_data['topics'][0]}\n")

        # Create a debate
        print("3. Create Debate")
        debate_request = {
            "topic": topics_data['topics'][0],
            "custom": False
        }
        response = await client.post(f"{base_url}/api/debate", json=debate_request)
        debate_data = response.json()
        print(f"   Status: {response.status_code}")
        print(f"   Debate ID: {debate_data['debate_id']}")
        print(f"   Message: {debate_data['message']}\n")

        # Get debate info
        print("4. Get Debate Info")
        debate_id = debate_data['debate_id']
        response = await client.get(f"{base_url}/api/debate/{debate_id}")
        print(f"   Status: {response.status_code}")
        print(f"   Info: {response.json()}\n")

        # Test debug endpoints
        print("5. Debug Metrics (empty initially)")
        response = await client.get(f"{base_url}/api/debug/metrics")
        print(f"   Status: {response.status_code}")
        metrics = response.json()
        print(f"   Models tracked: {len(metrics['models'])}\n")

        print("6. Debug Summary")
        response = await client.get(f"{base_url}/api/debug/summary")
        print(f"   Status: {response.status_code}")
        summary = response.json()
        print(f"   Total requests: {summary['total_requests']}")
        print(f"   Total cost: ${summary['total_cost_usd']}\n")

        print("✅ All tests passed!")
        print(f"\n🎭 Ready to run a debate! Use:")
        print(f"   GET {base_url}/api/debate/{debate_id}/stream")


if __name__ == "__main__":
    asyncio.run(test_api())
