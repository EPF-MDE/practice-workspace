class WorkspaceDataInMemory:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.commits: list[str] = []

    def read(self, path: str) -> bytes | None:
        return self.files.get(path)

    def write(self, files: dict[str, bytes], message: str) -> None:
        self.files.update(files)
        self.commits.append(message)
