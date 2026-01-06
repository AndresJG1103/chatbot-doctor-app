from fastapi import FastAPI

from app.api.chat import router as chat_router
from app.api.documents import router as documents_router


app = FastAPI(title="Doctor Chat API", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(chat_router)
app.include_router(documents_router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
