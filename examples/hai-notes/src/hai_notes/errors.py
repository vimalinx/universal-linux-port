from __future__ import annotations


class HAINotesError(Exception):
    code = "HAI_NOTES_ERROR"

    def as_dict(self) -> dict[str, object]:
        return {"error": self.code, "message": str(self)}


class NotFoundError(HAINotesError):
    code = "NOT_FOUND"


class ValidationError(HAINotesError):
    code = "VALIDATION_ERROR"


class StaleResourceError(HAINotesError):
    code = "STALE_RESOURCE"

    def __init__(self, resource: str, expected: int, current: int) -> None:
        super().__init__(f"{resource} expected revision {expected}, current revision is {current}")
        self.resource = resource
        self.expected = expected
        self.current = current

    def as_dict(self) -> dict[str, object]:
        return {
            "error": self.code,
            "message": str(self),
            "resource": self.resource,
            "expectedRevision": self.expected,
            "currentRevision": self.current,
        }
