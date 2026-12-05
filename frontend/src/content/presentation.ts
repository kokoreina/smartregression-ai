// Product labels for stable backend states; diagnostic values remain in details.
export function progressLabel(status: string, phase = ''): string {
  if (status === 'failed') return 'Chưa hoàn tất. Dữ liệu đã đọc vẫn được giữ.'
  if (status === 'interrupted') return 'Quá trình đọc bị gián đoạn. Bạn có thể tiếp tục.'
  if (status === 'partial') return 'Đã có kết quả; một số phần chưa được đọc.'
  if (status === 'completed') return 'Đã lưu kết quả.'
  if (status === 'queued') return 'Đang chờ đến lượt đọc dự án…'
  return phase.includes('AI') ? 'Đang chuẩn bị phần giải thích…' : 'Đang đọc và tìm hiểu dự án…'
}
export const friendlyErrors: Record<string, string> = {
  chat_data_not_ready: 'Chưa đọc xong dự án. Hãy tiếp tục đọc để trợ lý có thông tin trả lời.',
  chat_consent_required: 'Hãy cho phép sử dụng dữ liệu của phiên bản này trước khi gửi câu hỏi.',
  chat_context_changed: 'Dữ liệu dự án đã được bổ sung. Hãy bắt đầu cuộc trò chuyện mới và kiểm tra lại phạm vi dữ liệu.',
  no_evidence: 'Chưa tìm thấy đủ thông tin để trả lời. Hãy hỏi rõ chức năng hoặc đọc thêm phần liên quan.',
  ai_budget_exhausted: 'Tạm thời chưa thể gửi thêm câu hỏi. Hãy liên hệ người quản lý ứng dụng.',
  ai_quota_exhausted: 'Tạm thời chưa thể gửi thêm câu hỏi. Hãy liên hệ người quản lý ứng dụng.',
  assistant_unavailable: 'Trợ lý chưa sẵn sàng. Hãy thử lại sau.',
  repository_limit: 'Chưa đọc được phần này vì dữ liệu quá lớn. Bạn vẫn xem được dữ liệu đã lưu và có thể mở từng phần trong Kiến trúc.',
  repository_tree_limit: 'Dự án có quá nhiều mục để mở cùng lúc. Hãy mở từng phần trong Kiến trúc.',
  repository_tree_incomplete: 'Danh sách file chưa đầy đủ. Dữ liệu đã đọc vẫn được giữ.',
  github_authentication_failed: 'Chưa kết nối được kho mã nguồn. Vui lòng liên hệ người quản lý ứng dụng.',
  prompt_injection_rejected: 'Câu hỏi này có yêu cầu vượt quyền truy cập. Hãy chỉ hỏi về chức năng hoặc mã nguồn của dự án.',
  question_out_of_scope: 'Trợ lý chỉ trả lời về dự án đã chọn. Hãy hỏi về chức năng hoặc thay đổi của dự án này.',
  sensitive_question: 'Câu hỏi có thể chứa thông tin bí mật. Hãy bỏ mật khẩu hoặc khóa truy cập rồi gửi lại.',
}

export function statusLabel(value: string): string {
  return ({queued:'Đang chờ',running:'Đang xử lý',completed:'Đã hoàn tất',failed:'Chưa hoàn tất',interrupted:'Bị gián đoạn',partial:'Có kết quả một phần',not_run:'Chưa thực hiện',not_implemented:'Chưa hỗ trợ',skipped:'Không thực hiện',unknown:'Chưa xác định'} as Record<string,string>)[value] ?? 'Chưa xác định'
}
export function actionLabel(value: string): string {
  return ({commit:'Giải thích thay đổi',chat:'Hỏi đáp dự án',overview:'Tổng quan dự án',changes:'Giải thích ảnh hưởng',architecture:'Giải thích kiến trúc',hypothesis:'Phương án dự kiến',reading_guide:'Hướng dẫn đọc dự án',search:'Tìm chức năng',file:'Giải thích file',folder:'Giải thích thư mục'} as Record<string,string>)[value] ?? 'Yêu cầu giải thích'
}
export function activityLabel(value: string): string {
  return ({project_created:'Tạo dự án',project_updated:'Cập nhật dự án',project_archived:'Lưu trữ dự án',project_restored:'Khôi phục dự án',project_deleted:'Chuyển vào Thùng rác',project_purged:'Xóa vĩnh viễn dự án',project_recovered:'Khôi phục từ Thùng rác',snapshot_created:'Đã đọc dữ liệu phiên bản',repository_analysis_requested:'Yêu cầu đọc và phân tích',architecture_requested:'Yêu cầu đọc kiến trúc',scenario_created:'Lưu phương án thử',ai_requested:'Gửi yêu cầu trợ lý',ai_completed:'Đã lưu câu trả lời',ai_failed:'Yêu cầu trợ lý chưa hoàn tất',ai_interrupted:'Yêu cầu trợ lý bị gián đoạn',export_generated:'Chuẩn bị file xuất',run_created:'Tạo lượt phân tích',run_completed:'Hoàn tất phân tích',run_failed:'Phân tích chưa hoàn tất',run_interrupted:'Phân tích bị gián đoạn',note_created:'Tạo ghi chú',note_updated:'Cập nhật ghi chú',note_archived:'Lưu trữ ghi chú',member_invited:'Tạo lời mời thành viên',member_joined:'Thành viên tham gia dự án',member_removed:'Gỡ thành viên khỏi dự án'} as Record<string,string>)[value] ?? 'Hoạt động của dự án'
}
