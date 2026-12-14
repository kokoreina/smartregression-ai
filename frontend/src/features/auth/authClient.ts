import { friendlyErrors } from '../../content/presentation'
import type { components } from '../../types/generated'

export type CurrentUser = components['schemas']['CurrentUser']
export type AuthMessage = components['schemas']['AuthMessage']
type Registration = components['schemas']['Registration']
type Login = components['schemas']['Login']
type PasswordReset = components['schemas']['PasswordReset']
type PasswordChange = components['schemas']['PasswordChange']
type ProfileUpdate = components['schemas']['ProfileUpdate']
type EmailInput = components['schemas']['EmailInput']
type GithubOAuthStart = components['schemas']['GithubOAuthStart']

const messages: Record<string, string> = {
  chat_context_changed: 'Dữ liệu dự án đã thay đổi. Hãy bắt đầu cuộc trò chuyện mới để dùng thông tin hiện tại.',
  chat_consent_required: 'Bạn cần cho phép trợ lý sử dụng dữ liệu của phiên bản này trước khi gửi câu hỏi.',
  message_limit: 'Cuộc trò chuyện đã đủ dài. Hãy bắt đầu cuộc trò chuyện mới để hỏi tiếp.',
  thread_limit: 'Dự án đã đạt giới hạn cuộc trò chuyện được lưu. Hãy mở lại một cuộc trò chuyện có sẵn.',
  architecture_unavailable: 'Dịch vụ kiến trúc hệ thống chưa sẵn sàng. Bản đã lưu vẫn được giữ.',
  architecture_render_busy: 'Máy chủ đang bố trí sơ đồ khác. Dữ liệu vẫn được giữ; hãy thử hiển thị lại sau ít giây.',
  architecture_render_failed: 'Chưa bố trí được sơ đồ. Bản kiến trúc và bằng chứng vẫn còn trong danh sách bên dưới.',
  architecture_failed: 'Chưa đọc xong kiến trúc. Dữ liệu đã xử lý vẫn còn; hãy xem chi tiết hoặc tiếp tục.',
  architecture_consent_expired: 'Phạm vi gửi AI chưa được xác nhận hoặc đã hết hạn. Hãy mở lại phần xem trước và đồng ý.',
  architecture_scope_invalid: 'Thư mục được chọn không hợp lệ. Hãy chọn lại từ cây dự án.',
  architecture_profile_changed: 'Bộ phân tích đã được nâng cấp. Hãy tạo bản phân tích mới; kết quả cũ vẫn được giữ.',
  architecture_step_unknown: 'Một lượt AI trước đó chưa xác định được kết quả hoặc chi phí. Hệ thống không tự gửi lại lượt này; bản tĩnh vẫn dùng được.',
  architecture_lease_lost: 'Tác vụ đã bị gián đoạn. Hãy tải lại trạng thái trước khi tiếp tục.',
  repository_metadata_pending: 'Đang chuẩn bị thông tin phiên bản. Hãy kiểm tra trạng thái đồng bộ GitHub.',
  repository_metadata_integrity: 'Thông tin phiên bản đã lưu chưa vượt qua kiểm tra tính toàn vẹn.',
  repository_sync_unavailable: 'Dịch vụ kiểm tra phiên bản chưa sẵn sàng. Dữ liệu đã lưu vẫn được giữ.',
  github_authentication_failed: 'Credential GitHub phía backend không còn hợp lệ. Cần kiểm tra cấu hình máy chủ.',
  github_oauth_not_configured: 'Chưa cấu hình GitHub OAuth App trên máy chủ (cần SMARTREGRESSION_GITHUB_OAUTH_CLIENT_ID và SMARTREGRESSION_GITHUB_OAUTH_CLIENT_SECRET trong var/auth/web.env).',
  github_oauth_exchange_failed: 'Không xác thực được với GitHub. Hãy thử lại sau.',
  github_email_unverified: 'Tài khoản GitHub của bạn chưa có email đã xác thực để đăng nhập trực tiếp.',
  github_account_already_linked: 'Tài khoản GitHub này đã được liên kết với một tài khoản khác.',
  direct_api_navigation_blocked: 'Không cho phép mở trực tiếp đường dẫn API từ trình duyệt.',
  google_oauth_not_configured: 'Đăng nhập bằng Google chưa được kích hoạt trên máy chủ này. Quản trị viên cần cấu hình Google OAuth (SMARTREGRESSION_GOOGLE_OAUTH_CLIENT_ID và SECRET) trong môi trường máy chủ.',
  google_oauth_exchange_failed: 'Không xác thực được với Google. Hãy thử lại sau.',
  google_email_unverified: 'Email Google chưa được xác thực.',
  github_forbidden: 'GitHub từ chối quyền truy cập repo này. Dữ liệu đã lưu vẫn được giữ.',
  architecture_context_changed: 'Dữ liệu xem trước đã thay đổi. Hãy mở lại phần xem trước và đồng ý với đúng nội dung sẽ gửi.',
  excerpt_egress_consent_required: 'Hãy đồng ý gửi trích đoạn đã xem trước trước khi dùng AI.',
  metadata_egress_consent_required: 'Hãy đồng ý gửi thông tin dự án đã hiển thị trước khi dùng AI.',
  invalid_comparison: 'Hai phiên bản phải khác nhau. Hãy chọn lại mốc so sánh.',
  analysis_not_resumable: 'Tác vụ này không ở trạng thái có thể tiếp tục. Hãy mở kết quả hoặc tạo yêu cầu mới.',
  report_not_ready: 'Kết quả chưa sẵn sàng. Hệ thống vẫn giữ dữ liệu đã xử lý.',
  repository_empty: 'Repository chưa có commit để phân tích.',
  diagram_scope_limit: 'Phạm vi vượt 150 thành phần hoặc giới hạn dữ liệu. Hãy thu gọn nhánh, tìm theo đường dẫn hoặc mở một thư mục cụ thể.',
  diagram_unavailable: 'Dịch vụ sơ đồ chưa sẵn sàng. Nội dung đã lưu vẫn được giữ; hãy thử kết nối lại sau.',
  diagram_build_failed: 'Chưa tạo được sơ đồ. Hãy thử lại hoặc thu hẹp phạm vi.',
  diagram_state_unavailable: 'Chưa lưu được vị trí sơ đồ. Dữ liệu đang xem vẫn được giữ.',
  diagram_identity_mismatch: "Sơ đồ không khớp dự án hoặc phiên bản đã chọn. Hãy tải lại.",
  diagram_integrity_failed: 'Dữ liệu sơ đồ đã lưu không còn toàn vẹn. Cần kiểm tra backend.',
  diagram_cache_conflict: 'Kết quả bố trí khác với cache của cùng phiên bản. Kết quả cũ được giữ; cần kiểm tra cấu hình layout.',
  unknown_focus_path: 'File không nằm trong phần dữ liệu đang xem. Hãy chọn lại từ danh sách.',
  question_out_of_scope: 'Chỉ hỏi về mã nguồn, chức năng hoặc thay đổi của repo đã chọn. Hãy nêu file, symbol hoặc chức năng cần tìm.',
  prompt_injection_rejected: 'Yêu cầu thay đổi chỉ dẫn, tiết lộ bí mật hoặc thực hiện tác vụ ngoài phạm vi đã bị chặn. Bạn có thể hỏi về mã nguồn của repo.',
  untrusted_excerpt: "Trích đoạn có chỉ dẫn không tin cậy hoặc nội dung nhạy cảm nên chưa được gửi cho trợ lý. Hãy chọn đoạn khác.",
  invalid_credentials: 'Email hoặc mật khẩu chưa đúng.',
  authentication_required: 'Phiên đăng nhập đã hết hạn. Hãy đăng nhập lại.',
  email_verification_required: 'Hãy xác thực email để tiếp tục.',
  csrf_invalid: 'Biểu mẫu đã hết hạn. Hãy bấm gửi lại; thông tin chưa được gửi lại tự động.',
  invalid_origin: 'Địa chỉ mở ứng dụng không khớp cấu hình server.',
  invalid_host: 'Địa chỉ ứng dụng chưa được cho phép.',
  invalid_request: 'Thông tin chưa hợp lệ. Hãy kiểm tra lại các trường trong biểu mẫu.',
  weak_password: 'Mật khẩu phải từ 8 ký tự trở lên và gồm ít nhất 1 chữ hoa (A–Z), 1 chữ thường (a–z), 1 chữ số (0–9) và 1 ký tự đặc biệt (!@#$%&*...).',
  disposable_email_not_allowed: 'Không chấp nhận email ảo hoặc email dùng một lần. Vui lòng nhập địa chỉ email thật của bạn.',
  invalid_email_domain: 'Email không tồn tại hoặc tên miền không có máy chủ nhận thư. Hãy kiểm tra lại địa chỉ email thật của bạn.',
  email_domain_check_timeout: 'Chưa thể kiểm tra tên miền email lúc này. Hãy thử lại sau vài giây.',
  invalid_or_expired_token: 'Liên kết đã hết hạn hoặc được sử dụng. Hãy yêu cầu email mới.',
  rate_limited: 'Bạn đã thử quá nhiều lần. Vui lòng đợi trước khi thử lại.',
  authentication_unavailable: 'Dịch vụ tài khoản chưa được cấu hình hoặc đang tạm ngừng.',
  account_storage_unavailable: 'Chưa kết nối được dữ liệu tài khoản. Vui lòng thử lại sau.',
  ai_quota_exhausted: 'Tài khoản chưa được cấp lượt AI hoặc đã đạt giới hạn sử dụng. Bạn vẫn có thể xem kết quả đã lưu và phân tích trên máy.',
  ai_busy: 'Một yêu cầu AI đang được xử lý. Vui lòng đợi, không gửi lặp.',
  analysis_busy: 'Đã có phân tích đang chạy hoặc hệ thống đủ số lượt đồng thời. Vui lòng đợi.',
  project_archived: 'Dự án đã lưu trữ. Hãy khôi phục trước khi tạo phân tích mới.',
  idempotency_conflict: 'Mã yêu cầu đã dùng cho nội dung khác. Hãy kiểm tra lại lựa chọn.',
  github_rate_limit: 'GitHub đang giới hạn truy cập. Hãy đợi trước khi thử lại; báo cáo đã lưu vẫn mở được.',
  github_timeout: 'GitHub phản hồi quá chậm. Hãy thử lại sau hoặc mở báo cáo đã lưu.',
  github_unavailable: 'Chưa kết nối được GitHub. Kiểm tra mạng rồi thử lại sau.',
  github_repository_or_commit_not_found: 'Không tìm thấy dự án GitHub công khai hoặc phiên bản đã chọn. Kiểm tra đường dẫn và chọn lại phiên bản.',
  repository_lookup_failed: "Không đọc được dự án GitHub công khai. Kiểm tra URL, kết nối hoặc thử lại sau.",
  microservice_architecture_required: 'Dự án này không phải là dự án microservice, vui lòng chọn một dự án khác.',
  repository_limit: 'Lượt phân tích này vượt giới hạn dữ liệu. Khu vực Khám phá dùng cách đọc chọn lọc cho repo lớn; kết quả cũ vẫn được giữ.',
  repository_tree_limit: 'Cây vượt giới hạn 5.000 mục. Hãy chọn repo nhỏ hơn.',
  repository_tree_incomplete: "GitHub trả cây chưa đầy đủ. Chưa thể dùng dữ liệu phiên bản này.",
  snapshot_not_ready: 'Chưa đọc xong dữ liệu của phiên bản này. Hãy mở dự án và chọn Đọc và phân tích dự án.',
  snapshot_mismatch: 'Dữ liệu không khớp phiên bản đã chọn. Hãy đọc lại dữ liệu phiên bản.',
  explorer_snapshot_failed: 'Chưa đọc được dữ liệu dự án. Xem chi tiết lỗi hoặc tiếp tục từ phần đã đọc.',
  version_conflict: 'Dữ liệu đã được cập nhật ở phiên khác. Tải lại trước khi lưu.',
  active_project_limit: 'Tài khoản đã có 20 dự án hoạt động. Lưu trữ một dự án trước khi tạo thêm.',
  source_not_available: 'File chưa được đọc hoặc nội dung thuộc nhóm không được phép hiển thị trong phiên bản này.',
  source_range_limit: 'Đoạn nội dung quá dài. Hãy chọn tối đa 200 dòng và 20 KB.',
  excerpt_scope_mismatch: 'Trích đoạn không thuộc phần đang giải thích. Hãy xem lại file trước khi gửi.',
  excerpt_limit: 'Tổng trích đoạn vượt 20 KiB. Hãy chọn ít nội dung hơn.',
  ai_context_limit: 'Nội dung gửi AI quá dài. Hãy chọn ít file hoặc đoạn ngắn hơn.',
  no_evidence: 'Chưa tìm được bằng chứng phù hợp. Hãy đổi từ khóa hoặc chọn file khác.',
  assistant_unavailable: 'Trợ lý chưa sẵn sàng. Hãy kiểm tra backend và migration dữ liệu.',
  thread_not_found: 'Hội thoại không còn tồn tại hoặc bạn không có quyền truy cập.',
  thread_config_mismatch: 'Hội thoại gắn với bản phân tích trước. Hãy tạo hội thoại mới cho phiên bản đang xem.',
  unknown_watch_path: 'Có đường dẫn theo dõi không tồn tại ở nhánh đã chọn. Hãy kiểm tra cây thư mục.',
  watch_not_configured: 'Hãy lưu nhánh và vùng mã theo dõi trước khi kiểm tra thay đổi.',
  change_report_not_available: 'Chưa có báo cáo thay đổi cho commit này. Hãy đồng bộ nhánh rồi mở thông báo tương ứng.',
  invalid_search_query: 'Truy vấn cần 1–600 ký tự và tối đa 10 kết quả.',
  sensitive_question: 'Nội dung có dấu hiệu thông tin nhạy cảm. Hãy loại bỏ trước khi gửi.',
  sensitive_input: 'Nội dung có dấu hiệu thông tin nhạy cảm. Hãy loại bỏ trước khi lưu phương án.',
  report_view_not_found: "Dữ liệu phiên bản dashboard không còn khả dụng hoặc đã hết hạn. Hãy cập nhật tổng quan.",
  export_row_limit: 'Bộ lọc vượt 10.000 dòng. Hãy thu hẹp dự án hoặc khoảng thời gian.',
  invalid_report_filter: 'Bộ lọc thời gian chưa hợp lệ. Hãy chọn khoảng trong quá khứ và múi giờ hợp lệ.',
  invalid_github_username: 'Đường dẫn hoặc username GitHub chưa hợp lệ (ví dụ: https://github.com/ten-cua-ban hoặc ten-cua-ban).',
  github_user_not_found: 'Không tìm thấy tài khoản GitHub này. Hãy kiểm tra lại username.',
  project_owner_required: 'Chỉ chủ dự án mới có quyền thực hiện thao tác này.',
  project_member_limit: 'Dự án đã đạt giới hạn 20 thành viên đang hoạt động.',
  project_invite_limit: 'Dự án đang có quá nhiều lời mời chờ xử lý. Hãy thu hồi bớt trước khi tạo mới.',
  invite_not_found: 'Lời mời không tồn tại hoặc đã bị thu hồi.',
  invite_email_required: 'Vui lòng nhập email của tài khoản đã đăng ký trên hệ thống.',
  invite_user_not_found: 'Tài khoản này chưa được tạo trên hệ thống. Vui lòng yêu cầu thành viên đăng ký tài khoản trước khi mời.',
  already_project_member: 'Tài khoản này đã là thành viên trong dự án.',
  invite_already_pending: 'Tài khoản này đã có lời mời đang chờ xác nhận.',
  invite_invalid_or_expired: 'Lời mời không tồn tại, đã được sử dụng hoặc đã hết hạn.',
  invite_expired_or_used: 'Lời mời đã hết hạn hoặc đã được sử dụng.',
  invite_email_mismatch: 'Lời mời này được gửi cho email khác với tài khoản bạn đang đăng nhập.',
  already_project_owner: 'Tài khoản này đã là chủ sở hữu của dự án.',
  member_not_found: 'Không tìm thấy thành viên trong dự án.',
  invalid_watch_path: 'Đường dẫn theo dõi không hợp lệ (dùng đường dẫn tương đối như backend/src hoặc frontend/src).',
  too_many_watch_paths: 'Tối đa 20 đường dẫn theo dõi cho mỗi dự án.',
  invalid_ack_note: 'Ghi chú xác nhận không hợp lệ (tối đa 500 ký tự văn bản thuần).',
  notification_not_found: 'Thông báo không tồn tại hoặc bạn không có quyền xem.',
  commit_digest_context_changed: 'Nội dung bản tóm tắt tĩnh đã thay đổi. Hãy mở lại xem trước trước khi gọi AI.',
  impact_explanation_context_changed: 'Dữ liệu phân tích ảnh hưởng đã thay đổi. Hãy mở lại xem trước trước khi tạo giải thích AI.',
  impact_target_not_found: 'Không tìm thấy mối liên hệ ảnh hưởng này trong báo cáo commit hiện tại.',
  service_not_found: 'Không tìm thấy service này trong bản phân tích ảnh hưởng của commit hiện tại.',
  ai_provider_unavailable: 'Dịch vụ AI tạm thời chưa sẵn sàng. Bạn vẫn xem được bản phân tích tĩnh đầy đủ.',
  provider_unavailable: 'Máy chủ AI tạm thời quá tải hoặc chưa sẵn sàng. Vui lòng thử lại sau ít phút.',
  provider_timeout: 'AI phản hồi quá lâu (hết thời gian chờ). Vui lòng thử bấm lại.',
  provider_rate_limit: 'API AI đang chạm giới hạn tốc độ tạm thời. Vui lòng đợi vài giây rồi thử lại.',
  provider_budget: 'Dữ liệu gửi AI vượt giới hạn ngân sách của phiên này. Hãy thử lại hoặc xem chi tiết từng file.',
  provider_truncated: 'Phản hồi AI bị cắt ngắn do vượt độ dài tối đa. Vui lòng thử lại.',
  provider_invalid_output: 'AI trả về định dạng chưa hợp lệ cho yêu cầu này. Vui lòng bấm thử lại.',
  provider_auth: 'Khóa API AI trên máy chủ chưa hợp lệ hoặc đã hết hạn.',
  provider_permission: 'Tài khoản API AI chưa được cấp quyền cho model này.',
  provider_configuration: 'Cấu hình kết nối AI trên máy chủ chưa hợp lệ.',
  provider_transport: 'Mất kết nối tạm thời tới dịch vụ AI. Vui lòng thử lại.',
}

export class AccountError extends Error {
  constructor(public code: string, public status: number, public retryAfter?: number) {
    super(friendlyErrors[code] ?? messages[code] ?? 'Không thể hoàn tất yêu cầu. Hãy thử lại sau.')
  }
}

let csrf: string | null = null
let csrfRequest: Promise<string> | null = null
let generation = 0
export function clearAuthClient() { ++generation; csrf = null; csrfRequest = null }

async function token(): Promise<string> {
  if (csrf) return csrf
  if (!csrfRequest) {
    csrfRequest = fetch('/api/v1/auth/csrf', { credentials: 'same-origin', cache: 'no-store', signal: AbortSignal.timeout(5000) })
      .then(async response => {
        if (!response.ok) throw new AccountError('authentication_unavailable', response.status)
        const data: unknown = await response.json()
        if (typeof data !== 'object' || data === null || !('token' in data) || typeof data.token !== 'string') {
          throw new AccountError('authentication_unavailable', 503)
        }
        csrf = data.token
        return csrf
      }).finally(() => { csrfRequest = null })
  }
  return csrfRequest
}

function unauthenticated() { window.dispatchEvent(new Event('sr:session-expired')) }

async function request<T>(path: string, method = 'GET', body?: unknown, kind: 'json' | 'blob' = 'json'): Promise<T> {
  const started = generation
  try {
    const headers: Record<string, string> = {}
    const acquiresSnapshot = (method === 'POST' && (path === '/projects' || path.endsWith('/snapshots') || path.endsWith('/assistant/overview') || path.endsWith('/assistant/threads')))
      || (method === 'PUT' && path.endsWith('/assistant/watch'))
    if (method !== 'GET') {
      headers['Content-Type'] = 'application/json'
      headers['X-CSRF-Token'] = await token()
    }
    const response = await fetch(path.startsWith('/') ? `/api/v1${path}` : `/api/v1/auth/${path}`, {
      method, credentials: 'same-origin', cache: 'no-store', headers, signal: AbortSignal.timeout(acquiresSnapshot ? 180000 : 30000),
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    })
    if (response.ok && kind === 'blob') return await response.blob() as T
    if (response.status === 204) return undefined as T
    const data: unknown = await response.json()
    if (!response.ok) {
      const code = typeof data === 'object' && data !== null && 'code' in data && typeof data.code === 'string'
        ? data.code : 'request_failed'
      if (response.status === 401 && code !== 'invalid_credentials' && path !== 'login' && started === generation) { clearAuthClient(); unauthenticated() }
      if (code === 'csrf_invalid') {
        clearAuthClient()
        // Refresh only CSRF. A failed mutation is never replayed automatically.
        await token().catch(() => undefined)
      }
      const retry = Number(response.headers.get('retry-after'))
      throw new AccountError(code, response.status, retry > 0 ? retry : undefined)
    }
    if (['login', 'logout', 'reset-password', 'change-password'].includes(path)) clearAuthClient()
    return data as T
  } catch (error) {
    if (error instanceof AccountError) throw error
    throw new Error('Không kết nối được máy chủ. Hãy kiểm tra mạng rồi thử lại.')
  }
}

export const accountApi = {
  me: () => request<CurrentUser>('me'),
  login: (body: Login) => request<CurrentUser>('login', 'POST', body),
  register: (body: Registration) => request<AuthMessage>('register', 'POST', body),
  logout: () => request<AuthMessage>('logout', 'POST', {}),
  profile: (body: ProfileUpdate) => request<CurrentUser>('me', 'PATCH', body),
  startGithubOAuth: () => request<GithubOAuthStart>('github/oauth/start', 'POST', {}),
  startGithubLogin: () => request<GithubOAuthStart>('oauth/github/login', 'POST', {}),
  startGoogleLogin: () => request<GithubOAuthStart>('oauth/google/login', 'POST', {}),
  unlinkGithub: () => request<CurrentUser>('github', 'DELETE'),
  resend: (body: EmailInput) => request<AuthMessage>('resend-verification', 'POST', body),
  verificationStatus: () => request<{ verified: boolean }>('verification-status'),
  forgot: (body: EmailInput) => request<AuthMessage>('forgot-password', 'POST', body),
  verify: (value: string) => request<AuthMessage>('verify-email', 'POST', { token: value }),
  reset: (body: PasswordReset) => request<AuthMessage>('reset-password', 'POST', body),
  change: (body: PasswordChange) => request<AuthMessage>('change-password', 'POST', body),
}

// Product data shares cookie/CSRF handling and session-expiry invalidation.
export function productRequest<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  return request<T>(path, method, body)
}

export function productDownload(path: string): Promise<Blob> { return request<Blob>(path, 'POST', {}, 'blob') }
