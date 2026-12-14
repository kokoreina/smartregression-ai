"""Host Vietnamese controls; pinned executable viewer scripts remain byte-identical."""

import html
import json
import re

VI = {
    "Export": "Xuất sơ đồ",
    "Export diagram": "Xuất sơ đồ",
    "Export diagram (E)": "Xuất sơ đồ (E)",
    "Portable, clean outputs": "Lưu sơ đồ để chia sẻ",
    "Raster images": "Ảnh",
    "Image": "Ảnh",
    "Vector & motion": "Ảnh vector và chuyển động",
    "Vector and motion": "Ảnh vector và chuyển động",
    "Editable vector": "Ảnh vector",
    "Matches host theme": "Theo giao diện đang xem",
    "Always light": "Nền sáng",
    "Always dark": "Nền tối",
    "SVG · Auto": "SVG · Tự động",
    "SVG · Light": "SVG · Nền sáng",
    "SVG · Dark": "SVG · Nền tối",
    "Copy diagram": "Sao chép sơ đồ",
    "Legend": "Chú giải",
    "Security": "Bảo mật",
    "External": "Dịch vụ ngoài",
    "Message bus": "Hàng đợi và sự kiện",
    "Toggle color theme": "Đổi giao diện sáng/tối",
    "Toggle theme (T)": "Đổi giao diện (T)",
    "Light": "Sáng",
    "Dark": "Tối",
    "Diagram view controls": "Điều khiển sơ đồ",
    "Trace a directed route": "Xem đường đi theo mũi tên",
    "Trace route (R)": "Xem đường đi (R)",
    "ROUTE": "ĐƯỜNG ĐI",
    "Find a node": "Tìm thành phần",
    "Find a node (/)": "Tìm thành phần (/)",
    "Notes & index": "Ghi chú và danh sách",
    "Side panel": "Bảng chi tiết",
    "Collapse side panel": "Thu gọn bảng chi tiết",
    "Open diagram guide": "Hướng dẫn xem sơ đồ",
    "Diagram guide (?)": "Hướng dẫn (?)",
    "Zoom out": "Thu nhỏ",
    "Zoom out (-)": "Thu nhỏ (-)",
    "Zoom in": "Phóng to",
    "Zoom in (+)": "Phóng to (+)",
    "Reset diagram view": "Vừa khung sơ đồ",
    "Reset view (0)": "Vừa khung (0)",
    "READ": "ĐỌC",
    "MAP": "TỔNG QUAN",
    "FULL": "CHI TIẾT",
    "AUTO": "TỰ ĐỘNG",
    "Back": "Quay lại",
    "Close": "Đóng",
    "Copy": "Sao chép",
    "Relations": "Quan hệ",
    "Relationships": "Quan hệ",
    "Explain": "Giải thích",
    "Explanation": "Giải thích tĩnh",
    "EXPLANATION": "GIẢI THÍCH TĨNH",
    "Back to passport": "← Quay lại thẻ dịch vụ",
    "Semantic passport": "Hồ sơ dịch vụ",
    "SEMANTIC PASSPORT": "HỒ SƠ DỊCH VỤ",
    "Authored reach": "Kết nối trực tiếp",
    "AUTHORED REACH": "KẾT NỐI TRỰC TIẾP",
    "Upstream": "Gọi vào",
    "Downstream": "Gọi ra",
    "Full diagram detail": "Đang hiển thị đầy đủ chi tiết sơ đồ",
    "Zoom in to reveal relationship labels and node context": (
        "Phóng to để đọc nhãn quan hệ và thành phần"
    ),
    "Zoom in again to reveal tags and annotations": "Phóng to thêm để đọc nhãn và ghi chú",
}


def localize_controls(document):
    parts = re.split(r"(<script\b[^>]*>[\s\S]*?</script>)", document, flags=re.I)
    for index, part in enumerate(parts):
        if part.lower().startswith("<script"):
            if 'id="archify-i18n-data"' in part:
                start, end = part.index(">") + 1, part.lower().rindex("</script>")
                value = json.loads(part[start:end])
                value["messages"] = {
                    key: VI.get(text, text) for key, text in value["messages"].items()
                }
                payload = (
                    json.dumps(value, ensure_ascii=False)
                    .replace("<", "\\u003c")
                    .replace(">", "\\u003e")
                    .replace("&", "\\u0026")
                )
                parts[index] = part[:start] + payload + part[end:]
            continue
        for source, target in VI.items():
            source, target = html.escape(source, quote=True), html.escape(target, quote=True)
            part = part.replace(">" + source + "<", ">" + target + "<")
            for attribute in ("aria-label", "title"):
                part = part.replace(f'{attribute}="{source}"', f'{attribute}="{target}"')
        parts[index] = part
    return "".join(parts).replace('<html lang="en"', '<html lang="vi"', 1)
