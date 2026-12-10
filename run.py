
import asyncio
import uvicorn

# Use Windows Proactor event loop
asyncio.set_event_loop_policy(
    asyncio.WindowsProactorEventLoopPolicy()
)

if __name__ == "__main__":

    uvicorn.run(
        "main:app",
        host="127.0.0.1",
        port=8000,
        reload=False
    )
