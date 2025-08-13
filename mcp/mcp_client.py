import asyncio
import json
import aiohttp
import logging
from typing import Dict, Any, List, Optional

# Setup logger for this client
logger = logging.getLogger(__name__)

class MCPClient:
    """MCP client implementation"""
    
    def __init__(self, server_url: str):
        self.server_url = server_url
        self.session: Optional[aiohttp.ClientSession] = None
        self.message_id = 0
    
    async def connect(self):
        """Connect to the MCP server"""
        self.session = aiohttp.ClientSession()
        logger.info(f"Connected to MCP server at {self.server_url}")
    
    async def disconnect(self):
        """Disconnect from the MCP server"""
        if self.session:
            await self.session.close()
            logger.info("Disconnected from MCP server")
    
    def _get_next_id(self) -> int:
        """Get the next message ID"""
        self.message_id += 1
        return self.message_id
    
    async def _send_request(self, method: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
        """Send a request to the MCP server"""
        if not self.session:
            raise RuntimeError("Client not connected")
        
        message = {
            "jsonrpc": "2.0",
            "id": self._get_next_id(),
            "method": method
        }
        
        if params:
            message["params"] = params
        
        try:
            async with self.session.post(f"{self.server_url}/mcp", json=message) as response:
                response_data = await response.json()
                logger.info(f"Received response for {method}: {response_data}")
                return response_data
        except Exception as e:
            logger.error(f"Error sending request {method}: {e}")
            raise
    
    async def list_tools(self) -> List[Dict[str, Any]]:
        """List all available tools"""
        response = await self._send_request("tools/list")
        if "result" in response and "tools" in response["result"]:
            return response["result"]["tools"]
        else:
            logger.error(f"Error listing tools: {response}")
            return []
    
    async def list_resources(self) -> List[Dict[str, Any]]:
        """List all available resources"""
        response = await self._send_request("resources/list")
        if "result" in response and "resources" in response["result"]:
            return response["result"]["resources"]
        else:
            logger.error(f"Error listing resources: {response}")
            return []
    
    async def list_prompts(self) -> List[Dict[str, Any]]:
        """List all available prompts"""
        response = await self._send_request("prompts/list")
        if "result" in response and "prompts" in response["result"]:
            return response["result"]["prompts"]
        else:
            logger.error(f"Error listing prompts: {response}")
            return []
    
    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool with the given arguments"""
        params = {
            "name": name,
            "arguments": arguments
        }
        response = await self._send_request("tools/call", params)
        if "result" in response:
            return response["result"]
        else:
            logger.error(f"Error calling tool {name}: {response}")
            return {}

# Example usage
async def example():
    """Example of using the MCP client"""
    client = MCPClient("http://localhost:8090")
    
    try:
        # Connect to the server
        await client.connect()
        
        # List tools
        tools = await client.list_tools()
        print("Available tools:")
        for tool in tools:
            print(f"  - {tool['name']}: {tool['description']}")
        
        # List resources
        resources = await client.list_resources()
        print("\nAvailable resources:")
        for resource in resources:
            print(f"  - {resource['uri']}: {resource['name']}")
        
        # List prompts
        prompts = await client.list_prompts()
        print("\nAvailable prompts:")
        for prompt in prompts:
            print(f"  - {prompt['name']}: {prompt['description']}")
        
        # Call a tool
        print("\nCalling tool 'summarize_text'...")
        result = await client.call_tool("summarize_text", {"text": "This is a sample text to summarize."})
        print(f"Tool result: {result}")
        
    except Exception as e:
        logger.error(f"Error in example: {e}")
    finally:
        # Disconnect from the server
        await client.disconnect()

if __name__ == "__main__":
    # Set up logging
    logging.basicConfig(level=logging.INFO)
    
    # Run the example
    asyncio.run(example())