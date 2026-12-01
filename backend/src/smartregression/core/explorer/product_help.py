"""Curated application facts; never derived from untrusted repository content."""

import unicodedata

INTRODUCTION = (
    "SmartRegression giúp bạn hiểu cấu trúc repository GitHub, so sánh commit, "
    "xem ảnh hưởng tiềm năng của thay đổi và đọc giải thích AI có bằng chứng. "
    "Bắt đầu ở Dự án: thêm repo public, chọn commit rồi khám phá mã nguồn."
)
TOPICS = [
    dict(
        id="start",
        title="Bắt đầu sử dụng",
        text="Đăng ký, xác thực email, đăng nhập. Vào Dự án → Tạo dự án, nhập URL GitHub public. "
        "Tài khoản mới cần quota riêng để dùng Gemini; xem tĩnh không gọi AI.",
        route="/app/projects",
    ),
    dict(
        id="explorer",
        title="Khám phá cây và graph",
        text="Mở dự án → Khám phá. Tải snapshot theo SHA, chọn file trong cây hoặc graph "
        "để xem source, quan hệ phụ thuộc và bằng chứng. Graph có giới hạn hiển thị riêng.",
        route="/app/projects",
    ),
    dict(
        id="changes",
        title="Thay đổi file ảnh hưởng gì?",
        text="Để xem thay đổi thật, chọn base và target ở Phân tích commit. Để giả sử sửa file, "
        "dùng What-if hoặc hỏi kèm đường dẫn file trong chatbot. Phụ thuộc trực tiếp cách một "
        "cạnh import; gián tiếp từ hai cạnh. Đây là ảnh hưởng tiềm năng, không chứng minh có lỗi.",
        route="/app/projects",
    ),
    dict(
        id="assistant",
        title="Hỏi AI về repository",
        text="Chọn dự án trong chatbot, nêu câu hỏi hoặc đường dẫn file. Bật Gemini và đồng ý "
        "gửi câu hỏi/metadata. Source chỉ gửi khi có preview và consent riêng. "
        "Hội thoại gắn với commit; mở bằng chứng để đối chiếu.",
        route="/app/projects",
    ),
    dict(
        id="reports",
        title="Xuất và mở báo cáo",
        text="Tại kết quả phân tích có thể xuất JSON; dashboard có CSV và trang in/PDF. "
        "Mở file ở Báo cáo đã lưu. Mở báo cáo không tự chạy lại AI; file nhập không trở thành "
        "kết quả server đã xác thực.",
        route="/reports",
    ),
    dict(
        id="account",
        title="Tài khoản và quota",
        text="Tài khoản cho phép sửa tên hiển thị và đổi mật khẩu. Quên mật khẩu dùng email "
        "khôi phục. API key và quota ứng dụng là hai phần riêng; quota do người vận hành cấp, "
        "chatbot không tự tăng ngân sách.",
        route="/app/account",
    ),
]
LIMITATIONS = [
    "Hướng dẫn sản phẩm là tài liệu ứng dụng; bằng chứng mã nguồn thuộc repo và commit đã chọn.",
    "Phân tích Python/JavaScript có phạm vi hỗ trợ riêng; "
    "không chạy source hoặc regression test của repo.",
    "Gemini có thể sai, hết quota hoặc quá tải; kết quả tĩnh và báo cáo đã lưu vẫn dùng được.",
]


def normalized(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", value.lower().replace("đ", "d"))
        if not unicodedata.combining(c)
    )


def help_question(question):
    value = normalized(question)
    return any(
        word in value
        for word in [
            "smartregression",
            "cach su dung",
            "cach dung",
            "tao du an",
            "xuat bao cao",
            "quen mat khau",
            "quota",
            "dang nhap",
        ]
    )


def guide_text():
    return INTRODUCTION + "\n\n" + "\n\n".join(t["title"] + ": " + t["text"] for t in TOPICS)
