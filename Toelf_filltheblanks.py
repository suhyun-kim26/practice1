import streamlit as st
from docx import Document
import nltk
from nltk import word_tokenize
import random
import re

# ---------- NLTK 데이터 다운로드 ----------
try:
    nltk.data.find("tokenizers/punkt")
except LookupError:
    nltk.download("punkt", quiet=True)

try:
    nltk.data.find("tokenizers/punkt_tab")
except LookupError:
    nltk.download("punkt_tab", quiet=True)

# 알파벳과 숫자로만 이루어진 단어를 후보로 지정 (문장부호 제외)
TOKEN_CANDIDATE_RE = re.compile(r"^[A-Za-z0-9]+$")

def is_candidate_token(tok):
    # 최소 2글자 이상인 단어만 빈칸 후보로 설정 (1글자는 첫 글자를 주면 힌트가 무의미하므로)
    return bool(TOKEN_CANDIDATE_RE.match(tok)) and len(tok) > 1

def assemble_tokens(tokens):
    out = ""
    for i, t in enumerate(tokens):
        if i == 0:
            out += t
            continue
        if re.fullmatch(r"[^\w\s]", t):
            out += t
        else:
            out += " " + t
    return out

# ---------- 토플용 빈칸 10개 생성 함수 ----------
def generate_toefl_questions(file_like):
    src = Document(file_like)
    
    # 1. 문서 전체의 문단 구조와 토큰 파싱
    paragraphs_tokens = []
    all_candidate_positions = [] # (문단 인덱스, 토큰 인덱스) 저장
    
    for p_idx, para in enumerate(src.paragraphs):
        orig_text = para.text.strip()
        if not orig_text:
            paragraphs_tokens.append([])
            continue
            
        tokens = word_tokenize(orig_text)
        paragraphs_tokens.append(tokens)
        
        for t_idx, tok in enumerate(tokens):
            if is_candidate_token(tok):
                all_candidate_positions.append((p_idx, t_idx))
                
    # 2. 전체 후보 중 정확히 10개 랜덤 추출
    target_blank_count = 10
    if len(all_candidate_positions) < target_blank_count:
        target_blank_count = len(all_candidate_positions)
        
    chosen_positions = random.sample(all_candidate_positions, target_blank_count)
    
    # 정렬하여 번호가 지문 순서대로 매겨지도록 처리
    chosen_positions.sort(key=lambda x: (x[0], x[1]))
    
    # 3. 빈칸 적용 및 정답 맵 생성
    answer_map = {}
    next_blank_num = 1
    
    # 조작을 위해 기존 토큰 복사
    modified_paragraphs_tokens = [list(p) for p in paragraphs_tokens]
    
    for p_idx, t_idx in chosen_positions:
        original_word = paragraphs_tokens[p_idx][t_idx]
        
        # 첫 글자 노출 + 나머지 글자 수만큼 언더바(_) 처리
        first_letter = original_word[0]
        underbars = "_" * (len(original_word) - 1)
        hint_word = f"{first_letter}{underbars}"
        
        # 지문에는 (번호)a______ 형태로 표시
        modified_paragraphs_tokens[p_idx][t_idx] = f"({next_blank_num}){hint_word}"
        answer_map[next_blank_num] = original_word
        next_blank_num += 1
        
    # 4. 토큰들을 다시 문단 문자열로 조립
    question_paragraphs = []
    for p_tokens in modified_paragraphs_tokens:
        if not p_tokens:
            question_paragraphs.append("")
        else:
            question_paragraphs.append(assemble_tokens(p_tokens))
            
    return question_paragraphs, answer_map

# ---------- 채점 함수 ----------
def grade_answers(answer_map):
    total = len(answer_map)
    if total == 0:
        return 0, 0, []

    correct_count = 0
    results = []

    for num in sorted(answer_map.keys()):
        correct = answer_map[num]
        user_key = f"answer_{num}"
        user_ans = st.session_state.get(user_key, "")
        
        # 대소문자 공백 제거 후 비교 (토플 기준 엄격 채점 혹은 유연 채점 대비)
        user_norm = user_ans.strip().lower()
        correct_norm = correct.strip().lower()

        is_correct = (user_norm == correct_norm) and (user_norm != "")
        if is_correct:
            correct_count += 1

        results.append(
            {
                "num": num,
                "correct": correct,
                "user": user_ans,
                "is_correct": is_correct,
            }
        )

    return correct_count, total, results

# ---------------- Streamlit UI ----------------
st.set_page_config(page_title="TOEFL Reading Fill in the Blanks", layout="wide")

st.title("🎯 2026 TOEFL Reading Fill in the Blanks Generator")
st.markdown(
    "업로드한 .docx 지문에서 **정확히 10개의 단어**를 랜덤으로 추출하여 빈칸 문제를 생성합니다.\n"
    "단어의 **첫 글자만 제공**되며, 나머지는 언더바(`_`)로 표시됩니다. 오른쪽에서 답안을 입력하고 채점하세요!"
)

st.markdown("---")

uploaded_file = st.file_uploader("토플 리딩 지문 파일 업로드 (.docx)", type=["docx"])

# 초기화 버튼
if st.button("🧹 초기화 (새 텍스트로 시작)"):
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.rerun()

# 문제 생성
if uploaded_file is not None:
    if "questions" not in st.session_state:
        if st.button("📄 토플 빈칸 문제 생성 (10문항)"):
            try:
                uploaded_file.seek(0)
                questions, answer_map = generate_toefl_questions(uploaded_file)
                st.session_state["questions"] = questions
                st.session_state["answer_map"] = answer_map
                st.rerun()
            except Exception as e:
                st.error("문제 생성 중 오류가 발생했습니다.")
                st.exception(e)
else:
    st.info("먼저 영문 지문이 담긴 Word(.docx) 파일을 업로드하세요.")

st.markdown("---")

# 화면 분할 (좌측: 지문, 우측: 입력창)
col1, col2 = st.columns([1.2, 1.0])

with col1:
    st.header("📝 Reading Passage")
    if "questions" in st.session_state:
        for para in st.session_state["questions"]:
            if para.strip() == "":
                st.write("")
            else:
                st.markdown(para)
    else:
        st.caption("지문이 여기에 표시됩니다.")

with col2:
    st.header("✏️ Answer Sheet")
    if "answer_map" in st.session_state:
        answer_map = st.session_state["answer_map"]
        
        if len(answer_map) == 0:
            st.warning("텍스트에서 빈칸을 만들 수 있는 유효한 단어를 찾지 못했습니다.")
        else:
            st.write(f"총 {len(answer_map)}개의 빈칸이 생성되었습니다. 정답을 입력하세요.")
            
            # 입력 폼 생성
            for num in sorted(answer_map.keys()):
                # 유저가 첫 글자 힌트를 보고 입력하기 편하게 안내 속성 추가
                first_letter = answer_map[num][0]
                st.text_input(
                    label=f"Blank ({num}) - Starts with '{first_letter}'",
                    key=f"answer_{num}",
                    placeholder=f"{num}번 단어 입력",
                )

            if st.button("✅ 채점 및 결과 보기"):
                correct_count, total, results = grade_answers(answer_map)
                score_pct = (correct_count / total) * 100 if total > 0 else 0.0

                st.markdown("---")
                st.subheader("📊 Score Report")
                st.write(f"정답 개수: **{correct_count} / {total}**")
                st.write(f"성취도: **{score_pct:.1f}%**")

                for r in results:
                    num = r["num"]
                    correct = r["correct"]
                    user_ans = r["user"]
                    if r["is_correct"]:
                        st.success(f"⭕ ({num}) 정답! (입력: {user_ans})")
                    else:
                        if user_ans.strip() == "":
                            st.error(f"❌ ({num}) 무응답 ➔ 정답: **{correct}**")
                        else:
                            st.error(f"❌ ({num}) 오답 ➔ 입력: `{user_ans}` | 정답: **{correct}**")
    else:
        st.caption("문제가 생성되면 입력란이 활성화됩니다.")