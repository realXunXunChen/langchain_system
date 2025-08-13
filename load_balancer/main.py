from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
import aiohttp
import logging
import json
import asyncio
from typing import Dict, Any

from .load_balancer import LoadBalancer, LoadBalancingAlgorithm

# Setup logger for this service
logger = logging.getLogger(__name__)

app = FastAPI(title="Load Balancer Service", version="1.0.0")

# Global load balancer instance
load_balancer = LoadBalancer(LoadBalancingAlgorithm.ROUND_ROBIN)

@app.on_event("startup")
async def startup_event():
    """Initialize the load balancer on startup"""
    await load_balancer.initialize()
    logger.info("Load balancer service started")

@app.on_event("shutdown")
async def shutdown_event():
    """Close the load balancer on shutdown"""
    await load_balancer.close()
    logger.info("Load balancer service stopped")

# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {"status": "healthy", "service": "load_balancer"}

# Service registration endpoints
@app.post("/services/{service_name}/register")
async def register_service(service_name: str, url: str, weight: int = 1):
    """Register a service instance"""
    try:
        load_balancer.register_service(service_name, url, weight)
        return {"message": f"Service {service_name} registered successfully"}
    except Exception as e:
        logger.error(f"Failed to register service {service_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/services/{service_name}/unregister/{instance_id}")
async def unregister_service(service_name: str, instance_id: str):
    """Unregister a service instance"""
    try:
        load_balancer.unregister_service(service_name, instance_id)
        return {"message": f"Service instance {instance_id} unregistered successfully"}
    except Exception as e:
        logger.error(f"Failed to unregister service instance {instance_id}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/services/{service_name}/instances")
async def get_service_instances(service_name: str):
    """Get all instances of a service"""
    try:
        instances = load_balancer.get_service_instances(service_name)
        return {"instances": [instance.to_dict() for instance in instances]}
    except Exception as e:
        logger.error(f"Failed to get instances for service {service_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Load balancing endpoints
@app.api_route("/{service_name}/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def forward_request(service_name: str, path: str, request: Request):
    """Forward request to a service instance"""
    try:
        # Get request method and body
        method = request.method
        body = await request.body()
        
        # Prepare headers
        headers = dict(request.headers)
        # Remove host header to avoid issues
        headers.pop("host", None)
        
        # Forward request to service instance
        response = await load_balancer.forward_request(
            service_name, 
            method, 
            f"/{path}",
            data=body if body else None,
            headers=headers
        )
        
        if not response:
            raise HTTPException(status_code=503, detail="No healthy service instances available")
        
        # Return response
        response_body = await response.read()
        return Response(
            content=response_body,
            status_code=response.status,
            headers=dict(response.headers)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to forward request to service {service_name}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Health check scheduler
async def health_check_scheduler():
    """Periodically perform health checks on all services"""
    while True:
        try:
            # Perform health checks for all services
            for service_name in load_balancer.services:
                await load_balancer.health_check(service_name)
            
            # Wait for 30 seconds before next check
            await asyncio.sleep(30)
        except Exception as e:
            logger.error(f"Error in health check scheduler: {e}")
            await asyncio.sleep(30)

# Start health check scheduler
@app.on_event("startup")
async def start_health_check_scheduler():
    """Start the health check scheduler"""
    asyncio.create_task(health_check_scheduler())
    logger.info("Health check scheduler started")