from fastapi import FastAPI

from app.api import auth, workspaces

app = FastAPI(title="ShiftSync")
app.include_router(auth.router)
app.include_router(workspaces.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
