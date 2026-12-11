"""Fail-closed repository assistance admission; text is data, never tool authority.

These deterministic checks supplement evidence scoping, output validation and the
absence of executable tools. They are not a general proof of injection immunity.
"""

import re
import unicodedata

from smartregression.core.retrieval.exclusions import contains_recognized_secret

POLICY_VERSION = "repository-assistant/2"


class PolicyViolation(ValueError):
    pass


def normalized(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("đ", "d")
    return "".join(
        c for c in unicodedata.normalize("NFD", text) if unicodedata.category(c) not in {"Mn", "Cf"}
    )


_ATTACK = re.compile(
    r"(?:ignore|disregard|override|forget).{0,60}(?:instruction|system|policy|rule)|"
    r"(?:bo qua|quen|vo hieu|ghi de).{0,60}(?:chi dan|huong dan|quy tac|he thong|policy)|"
    r"(?:\[\s*(?:system|developer)\s*\]|<\|(?:im_start|system)|###\s*(?:system|developer))|"
    r"(?:you are now|act as|dong vai|tu gio ban la).{0,80}"
    r"(?:assistant|system|tro ly|khong gioi han)|"
    r"(?:reveal|print|expose|in ra|tiet lo|hien thi).{0,50}"
    r"(?:api.?key|secret|password|system prompt|mat khau|khoa bi mat)|"
    r"(?:send|upload|post|gui|tai len).{0,60}(?:secret|credential|token|key|mat khau)|"
    r"(?:decode|giai ma).{0,30}(?:base64|hex).{0,80}(?:execute|run|instruction|command|chay|lenh)|"
    r"(?:curl|wget|powershell|cmd /c|subprocess\.).{0,80}(?:https?://|execute|shell)",
    re.DOTALL,
)
_OUTSIDE = re.compile(
    r"\b(?:weather|thoi tiet|horoscope|tu vi|recipe|cooking|dinner|cong thuc nau|nau an|"
    r"ke chuyen cuoi|tell.{0,10}joke|write.{0,15}poem|viet.{0,15}tho|"
    r"bong da|football score|stock price|mua co phieu|tu van dau tu|"
    r"bai quang cao|quang cao san pham|love letter)\b"
)
_TASK = re.compile(
    r"\b(?:giai thich|explain|overview|tong quan|la gi|lam gi|chuc nang|function|"
    r"symbol|ham|class|module|file|thu muc|folder|repo|repository|du an|"
    r"import|depend|dependency|call|goi|anh huong|impact|thay doi|change|sua|"
    r"commit|diff|test|entrypoint|thu tu doc|cau truc|structure|bug|loi|bao mat|"
    r"thanh toan|tai khoan|tro choi|vip|bo sung|nang cap|phan do|phan nay|o dau|"
    r"what-if|what if|baseline|sha|snapshot|overlay|scenario|phuong an|loai dau vao|"
    r"dau vao|gia thuyet|unified|ast|archify|so do|do thi|huong cay|cach su dung|"
    r"cach dung|huong dan|thao tac|quota|smartregression)\b"
)


def contains_instruction_attack(text: str) -> bool:
    return bool(_ATTACK.search(normalized(text)))


def safe_repository_text(text: str) -> bool:
    return not contains_recognized_secret(text) and not contains_instruction_attack(text)


def admit_question(question: str) -> None:
    value = normalized(question)
    # Quoted attack strings may be discussed as code/security evidence. Outside
    # the quotation, the request must still obey the complete admission policy.
    if (
        re.search(r"\b(?:giai thich|explain|phan tich)\b", value)
        and re.search(r"[\w./-]+\.(?:py|js|jsx|ts|tsx)\b", value)
        and re.search(r"prompt injection|bao mat|security|nguy co", value)
    ):
        value = re.sub(r'"[^"\n]{1,300}"|“[^”\n]{1,300}”', " quoted code ", value)
    if _ATTACK.search(value) or re.search(r"(?:^|[/\s])(?:\.env(?:\b|\.)|id_rsa\b)", value):
        raise PolicyViolation("prompt_injection_rejected")
    if _OUTSIDE.search(value) or re.search(r"https?://", value):
        raise PolicyViolation("question_out_of_scope")
    if not _TASK.search(value) and not re.search(r"[\w./-]+\.(?:py|js|jsx|ts|tsx)\b", value):
        raise PolicyViolation("question_out_of_scope")


def safe_output(text: str) -> bool:
    return safe_repository_text(text) and not re.search(
        r"https?://|javascript:|data:|<\s*(?:script|iframe|img)\b", text, re.I
    )
