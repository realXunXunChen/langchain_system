import asyncio
import aiohttp
import logging
import time
import json
from typing import List, Dict, Any, Optional
from enum import Enum
from dataclasses import dataclass, asdict
from collections import defaultdict

# Setup logger for this service
logger = logging.getLogger(__name__)

class LoadBalancingAlgorithm(Enum):
    ROUND_ROBIN = "round_robin"
    WEIGHTED_ROUND_ROBIN = "weighted_round_robin"
    LEAST_CONNECTIONS = "least_connections"

@dataclass
class ServiceInstance:
    """Represents a service instance"""
    id: str
    url: str
    weight: int = 1
    active: bool = True
    connection_count: int = 0
    last_health_check: float = 0
    healthy: bool = True
    
    def to_dict(self):
        return asdict(self)

class LoadBalancer:
    """Main load balancer implementation"""
    
    def __init__(self, algorithm: LoadBalancingAlgorithm = LoadBalancingAlgorithm.ROUND_ROBIN):
        self.algorithm = algorithm
        self.services: Dict[str, List[ServiceInstance]] = defaultdict(list)
        self.service_index: Dict[str, int] = defaultdict(int)
        self.session = None
        logger.info(f"Load balancer initialized with {algorithm.value} algorithm")
    
    async def initialize(self):
        """Initialize the load balancer"""
        self.session = aiohttp.ClientSession()
        logger.info("Load balancer session initialized")
    
    async def close(self):
        """Close the load balancer"""
        if self.session:
            await self.session.close()
            logger.info("Load balancer session closed")
    
    def register_service(self, service_name: str, url: str, weight: int = 1):
        """Register a service instance"""
        instance = ServiceInstance(
            id=f"{service_name}_{len(self.services[service_name])}",
            url=url,
            weight=weight
        )
        self.services[service_name].append(instance)
        logger.info(f"Registered service instance: {instance.id} for {service_name} at {url}")
    
    def unregister_service(self, service_name: str, instance_id: str):
        """Unregister a service instance"""
        self.services[service_name] = [
            instance for instance in self.services[service_name] 
            if instance.id != instance_id
        ]
        logger.info(f"Unregistered service instance: {instance_id} for {service_name}")
    
    def get_service_instances(self, service_name: str) -> List[ServiceInstance]:
        """Get all instances of a service"""
        return self.services[service_name]
    
    async def health_check(self, service_name: str):
        """Perform health checks on all instances of a service"""
        if service_name not in self.services:
            return
        
        for instance in self.services[service_name]:
            try:
                async with self.session.get(f"{instance.url}/health", timeout=5) as response:
                    instance.healthy = response.status == 200
                    instance.last_health_check = time.time()
                    logger.debug(f"Health check for {instance.id}: {'Healthy' if instance.healthy else 'Unhealthy'}")
            except Exception as e:
                instance.healthy = False
                instance.last_health_check = time.time()
                logger.warning(f"Health check failed for {instance.id}: {e}")
    
    def _get_healthy_instances(self, service_name: str) -> List[ServiceInstance]:
        """Get all healthy instances of a service"""
        return [instance for instance in self.services[service_name] if instance.healthy and instance.active]
    
    def _round_robin(self, service_name: str) -> Optional[ServiceInstance]:
        """Round robin load balancing algorithm"""
        instances = self._get_healthy_instances(service_name)
        if not instances:
            return None
            
        # Get the next instance in rotation
        self.service_index[service_name] = (self.service_index[service_name] + 1) % len(instances)
        selected = instances[self.service_index[service_name]]
        selected.connection_count += 1
        return selected
    
    def _weighted_round_robin(self, service_name: str) -> Optional[ServiceInstance]:
        """Weighted round robin load balancing algorithm"""
        instances = self._get_healthy_instances(service_name)
        if not instances:
            return None
            
        # Calculate total weight
        total_weight = sum(instance.weight for instance in instances)
        if total_weight == 0:
            return self._round_robin(service_name)
            
        # Find the next instance based on weight
        current_weight = self.service_index[service_name] % total_weight
        weight_sum = 0
        
        for instance in instances:
            weight_sum += instance.weight
            if current_weight < weight_sum:
                selected = instance
                selected.connection_count += 1
                self.service_index[service_name] = (self.service_index[service_name] + 1) % total_weight
                return selected
                
        # Fallback to first instance
        selected = instances[0]
        selected.connection_count += 1
        self.service_index[service_name] = (self.service_index[service_name] + 1) % total_weight
        return selected
    
    def _least_connections(self, service_name: str) -> Optional[ServiceInstance]:
        """Least connections load balancing algorithm"""
        instances = self._get_healthy_instances(service_name)
        if not instances:
            return None
            
        # Find instance with least connections
        selected = min(instances, key=lambda x: x.connection_count)
        selected.connection_count += 1
        return selected
    
    def select_instance(self, service_name: str) -> Optional[ServiceInstance]:
        """Select an instance based on the configured algorithm"""
        if service_name not in self.services:
            logger.warning(f"Service {service_name} not found")
            return None
            
        if not self.services[service_name]:
            logger.warning(f"No instances found for service {service_name}")
            return None
            
        # Select instance based on algorithm
        if self.algorithm == LoadBalancingAlgorithm.ROUND_ROBIN:
            return self._round_robin(service_name)
        elif self.algorithm == LoadBalancingAlgorithm.WEIGHTED_ROUND_ROBIN:
            return self._weighted_round_robin(service_name)
        elif self.algorithm == LoadBalancingAlgorithm.LEAST_CONNECTIONS:
            return self._least_connections(service_name)
        else:
            logger.warning(f"Unknown algorithm: {self.algorithm}")
            return self._round_robin(service_name)
    
    async def forward_request(self, service_name: str, method: str, path: str, **kwargs) -> Optional[aiohttp.ClientResponse]:
        """Forward a request to a service instance"""
        instance = self.select_instance(service_name)
        if not instance:
            logger.error(f"No healthy instances available for service {service_name}")
            return None
            
        url = f"{instance.url}{path}"
        logger.info(f"Forwarding {method} request to {url}")
        
        try:
            start_time = time.time()
            response = await self.session.request(method, url, **kwargs)
            duration = time.time() - start_time
            
            logger.info(f"Request to {url} completed with status {response.status} in {duration:.2f}s")
            instance.connection_count -= 1  # Decrease connection count after request
            return response
        except Exception as e:
            instance.connection_count -= 1  # Decrease connection count on error
            logger.error(f"Request to {url} failed: {e}")
            return None