import asyncio
import json
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, asdict
from enum import Enum

# Setup logger for this service
logger = logging.getLogger(__name__)

@dataclass
class Tool:
    """Represents an MCP tool"""
    name: str
    description: str
    input_schema: Dict[str, Any]

@dataclass
class Resource:
    """Represents an MCP resource"""
    uri: str
    name: str
    description: str
    mime_type: str

@dataclass
class Prompt:
    """Represents an MCP prompt"""
    name: str
    description: str
    prompt: str

class MCPMessageType(Enum):
    """MCP message types"""
    REQUEST = "request"
    RESPONSE = "response"
    NOTIFICATION = "notification"

class MCPServer:
    """Main MCP server implementation"""
    
    def __init__(self, name: str, version: str):
        self.name = name
        self.version = version
        self.tools: Dict[str, Tool] = {}
        self.resources: Dict[str, Resource] = {}
        self.prompts: Dict[str, Prompt] = {}
        self.request_handlers: Dict[str, Callable] = {}
        self.logger = logging.getLogger(f"{__name__}.{name}")
        self.logger.info(f"MCP Server '{name}' initialized")
    
    def register_tool(self, tool: Tool):
        """Register a tool with the server"""
        self.tools[tool.name] = tool
        self.logger.info(f"Registered tool: {tool.name}")
    
    def register_resource(self, resource: Resource):
        """Register a resource with the server"""
        self.resources[resource.uri] = resource
        self.logger.info(f"Registered resource: {resource.uri}")
    
    def register_prompt(self, prompt: Prompt):
        """Register a prompt with the server"""
        self.prompts[prompt.name] = prompt
        self.logger.info(f"Registered prompt: {prompt.name}")
    
    def register_request_handler(self, method: str, handler: Callable):
        """Register a request handler for a method"""
        self.request_handlers[method] = handler
        self.logger.info(f"Registered handler for method: {method}")
    
    async def handle_request(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Handle an incoming MCP request"""
        try:
            method = message.get("method")
            params = message.get("params", {})
            message_id = message.get("id")
            
            self.logger.info(f"Handling request: {method}")
            
            if method in self.request_handlers:
                handler = self.request_handlers[method]
                result = await handler(params) if asyncio.iscoroutinefunction(handler) else handler(params)
                
                return {
                    "jsonrpc": "2.0",
                    "id": message_id,
                    "result": result
                }
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": message_id,
                    "error": {
                        "code": -32601,
                        "message": f"Method not found: {method}"
                    }
                }
        except Exception as e:
            self.logger.error(f"Error handling request: {e}")
            return {
                "jsonrpc": "2.0",
                "id": message.get("id"),
                "error": {
                    "code": -32603,
                    "message": str(e)
                }
            }
    
    async def list_tools(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List all available tools"""
        return {
            "tools": [asdict(tool) for tool in self.tools.values()]
        }
    
    async def list_resources(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List all available resources"""
        return {
            "resources": [asdict(resource) for resource in self.resources.values()]
        }
    
    async def list_prompts(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """List all available prompts"""
        return {
            "prompts": [asdict(prompt) for prompt in self.prompts.values()]
        }
    
    async def get_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get a specific tool by name"""
        name = params.get("name")
        if name in self.tools:
            return asdict(self.tools[name])
        else:
            return {
                "error": {
                    "code": -32601,
                    "message": f"Tool not found: {name}"
                }
            }
    
    async def get_resource(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get a specific resource by URI"""
        uri = params.get("uri")
        if uri in self.resources:
            return asdict(self.resources[uri])
        else:
            return {
                "error": {
                    "code": -32601,
                    "message": f"Resource not found: {uri}"
                }
            }
    
    async def get_prompt(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Get a specific prompt by name"""
        name = params.get("name")
        if name in self.prompts:
            return asdict(self.prompts[name])
        else:
            return {
                "error": {
                    "code": -32601,
                    "message": f"Prompt not found: {name}"
                }
            }
    
    async def call_tool(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Call a tool with the given arguments"""
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        if name in self.tools:
            # In a real implementation, this would actually call the tool
            # For now, we'll just return a success message
            self.logger.info(f"Calling tool '{name}' with arguments: {arguments}")
            return {
                "content": [{
                    "type": "text",
                    "text": f"Tool '{name}' called successfully with arguments: {arguments}"
                }]
            }
        else:
            return {
                "error": {
                    "code": -32601,
                    "message": f"Tool not found: {name}"
                }
            }
    
    def initialize_handlers(self):
        """Initialize the default request handlers"""
        self.register_request_handler("tools/list", self.list_tools)
        self.register_request_handler("tools/get", self.get_tool)
        self.register_request_handler("tools/call", self.call_tool)
        self.register_request_handler("resources/list", self.list_resources)
        self.register_request_handler("resources/get", self.get_resource)
        self.register_request_handler("prompts/list", self.list_prompts)
        self.register_request_handler("prompts/get", self.get_prompt)