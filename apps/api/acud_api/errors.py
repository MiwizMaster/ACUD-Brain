from fastapi import HTTPException


class Forbidden(HTTPException):
    def __init__(self, detail="Không có quyền thực hiện thao tác này"):
        super().__init__(403, detail)


class NotFound(HTTPException):
    def __init__(self, detail="Không tìm thấy"):
        super().__init__(404, detail)


class Conflict(HTTPException):
    def __init__(self, detail="Xung đột phiên bản (dữ liệu đã thay đổi)"):
        super().__init__(409, detail)


class Unprocessable(HTTPException):
    def __init__(self, detail="Dữ liệu không hợp lệ"):
        super().__init__(422, detail)


class Gate(HTTPException):
    """Điều kiện nghiệp vụ chưa đạt (chặn duyệt/xuất)."""
    def __init__(self, detail):
        super().__init__(409, detail)
