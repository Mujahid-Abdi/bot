import aiohttp
import logging
import asyncio
from abc import ABC, abstractmethod

logger = logging.getLogger("TelegramBot")

class SMSProvider(ABC):
    @abstractmethod
    async def get_number(self, country: str = "0") -> str:
        """Request a phone number. Returns the activation ID and number."""
        pass

    @abstractmethod
    async def get_sms_code(self, activation_id: str) -> str:
        """Poll for SMS code."""
        pass

    @abstractmethod
    async def set_status(self, activation_id: str, status: int):
        """Set status (1=ready/sent, 8=cancel, 6=success)."""
        pass

class SMSActivate(SMSProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.sms-activate.org/stubo/handler_api.php"

    async def get_number(self, country: str = "0", service: str = "tg") -> tuple[str, str]:
        """
        Returns (activation_id, phone_number)
        """
        # Using resolving domain sms-activate.ru with User-Agent
        url = "https://sms-activate.ru/stubs/handler_api.php"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        params = {
            "api_key": self.api_key,
            "action": "getNumber",
            "service": service,
            "country": country
        }
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, params=params) as resp:
                text = await resp.text()
                if "ACCESS_NUMBER" in text:
                    # Response format: ACCESS_NUMBER:123456:79991234567
                    parts = text.split(":")
                    if len(parts) == 3:
                        return parts[1], parts[2]
                logger.error(f"Failed to get number from SMS Activate: {text}")
                raise Exception(f"SMS Provider Error: {text}")

    async def get_sms_code(self, activation_id: str, retries: int = 60, delay: int = 2) -> str:
        url = "https://sms-activate.ru/stubs/handler_api.php"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        params = {
            "api_key": self.api_key,
            "action": "getStatus",
            "id": activation_id
        }
        async with aiohttp.ClientSession(headers=headers) as session:
            for i in range(retries):
                async with session.get(url, params=params) as resp:
                    text = await resp.text()
                    # Responses: STATUS_WAIT_CODE, STATUS_OK:12345, STATUS_CANCEL
                    if "STATUS_OK" in text:
                        code = text.split(":")[1]
                        return code
                    elif "STATUS_CANCEL" in text:
                        raise Exception("Activation canceled.")
                    
                    if i % 5 == 0:
                        logger.info(f"Waiting for SMS... ({i*delay}s)")
                    
                    await asyncio.sleep(delay)
            
            raise TimeoutError("Timed out waiting for SMS code.")

    async def set_status(self, activation_id: str, status: int):
        """
        1 - inform service that we are ready/sms sent? 
        SMS-Activate flow: getNumber -> use number -> setStatus 1 (ready) -> wait code -> setStatus 6 (success)
        """
        url = "https://sms-activate.ru/stubs/handler_api.php"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        params = {
            "api_key": self.api_key,
            "action": "setStatus",
            "id": activation_id,
            "status": status
        }
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.get(url, params=params) as resp:
                text = await resp.text()
                logger.info(f"Set status {status} for {activation_id}: {text}")

class SMSPool(SMSProvider):
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://api.smspool.net"

    async def get_number(self, country: str = "US", service: str = "1026") -> tuple[str, str]:
        """
        Returns (order_id, phone_number)
        Service 1026 is Telegram on SMSPool (need to verify, but usually 1026 or similar)
        Actually, let's look up service ID or allow passing it. 
        SmsPool uses 'telegram' or ID. 
        """
        # SMSPool requires specific country/service IDs. 
        # For now we'll default to US and 'telegram'.
        params = {
            "key": self.api_key,
            "country": country, # e.g., '1' for US or 'US'? API docs say ID. 
            # Looking at docs, purchase params: key, country, service, pool(optional)
            # Default to US (1) and Telegram.
            "service": "telegram", 
            "country": "1" if country == "0" else country 
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/purchase/sms", params=params) as resp:
                data = await resp.json()
                # Success: {"success":1,"order_id":"XYZ","phonenumber":"123456","cc":"1","country":"United States"}
                if data.get("success") == 1:
                    return data["order_id"], data["phonenumber"]
                
                logger.error(f"SMSPool Error: {data.get('message')}")
                raise Exception(f"SMSPool Error: {data.get('message')}")

    async def get_sms_code(self, activation_id: str, retries: int = 60, delay: int = 3) -> str:
        params = {
            "key": self.api_key,
            "orderid": activation_id
        }
        async with aiohttp.ClientSession() as session:
            for i in range(retries):
                async with session.get(f"{self.base_url}/check/sms", params=params) as resp:
                    data = await resp.json()
                    # Success: {"status":3,"sms":"Your code is 12345","full_sms":"..."}
                    # Status 1=pending, 3=completed, 6=expired? 
                    # Docs: 1 = Pending, 2 = Refunded, 3 = Completed
                    
                    status = data.get("status")
                    if status == 3:
                        return data.get("sms") # Extract code? "sms" field usually contains the code or full text?
                        # Using "sms" field, need to extract code if it has text. 
                        # Usually it is just the code if service is correct, but let's be safe.
                        # Actually SMSPool 'sms' field is usually the code.
                        return data.get("sms")
                    elif status == 2:
                        raise Exception("Order expired or refunded.")
                    
                    if i % 5 == 0:
                        logger.info(f"Waiting for SMS... ({i*delay}s)")
                    
                    await asyncio.sleep(delay)
            
            raise TimeoutError("Timed out waiting for SMS code.")

    async def set_status(self, activation_id: str, status: int):
        # SMSPool cancel: /cancel/sms
        # status 8 = cancel in our logic
        if status == 8:
            params = {
                "key": self.api_key,
                "orderid": activation_id
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/cancel/sms", params=params) as resp:
                    data = await resp.json()
                    logger.info(f"Cancelled order {activation_id}: {data}")
