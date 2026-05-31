from importlib import import_module


def main() -> None:
    import uvicorn

    uvicorn.run(import_module("app.main").app, host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()