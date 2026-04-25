"""
LangChain LCEL Chains — 3-key rotation for Groq and Gemini.
Vision chain : Groq llama-4-scout → Gemini 2.0-flash
Text chain   : Groq llama-3.3-70b → Gemini 2.0-flash → OpenAI gpt-4o-mini
No local LLMs.
"""
import sys, pathlib, json, time
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))

try:
    from langchain_core.prompts import ChatPromptTemplate
    from langchain_core.messages import HumanMessage
    from langchain_core.output_parsers import PydanticOutputParser
    from langchain_core.exceptions import OutputParserException
    _LC_AVAILABLE = True
except ImportError:
    _LC_AVAILABLE = False
    print('[Chains] LangChain not installed — using raw api_client fallback')

import config
from ai.circuit_breaker import breaker
from ai.schemas import StudentInfoSchema, AnswerExtractionSchema, ScoringResultSchema


# ── Lazy LLM factories (key-rotating) ────────────────────────────────────────

def _get_groq_llm(model=None):
    if not _LC_AVAILABLE or not config.GROQ_KEYS:
        return None
    try:
        from utils.groq_key_manager import active_key
        key = active_key()
        if not key:
            return None
        from langchain_groq import ChatGroq
        return ChatGroq(
            model=model or config.GROQ_TEXT,
            groq_api_key=key,
            temperature=0,
            max_tokens=2048,
        )
    except Exception as e:
        print(f'[Chains] Groq LLM init: {e}')
        return None


def _get_gemini_llm(model=None):
    if not _LC_AVAILABLE or not config.GEMINI_KEYS:
        return None
    try:
        from utils.gemini_key_manager import active_key
        key = active_key()
        if not key:
            return None
        from langchain_google_genai import ChatGoogleGenerativeAI
        return ChatGoogleGenerativeAI(
            model=model or config.GEMINI_VISION_MODEL,
            google_api_key=key,
            temperature=0,
            max_output_tokens=2048,
        )
    except Exception as e:
        print(f'[Chains] Gemini LLM init: {e}')
        return None


def _get_openai_llm():
    if not _LC_AVAILABLE or not config.OPENAI_API_KEY:
        return None
    try:
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=config.OPENAI_MODELS[0],
            openai_api_key=config.OPENAI_API_KEY,
            temperature=0,
            max_tokens=2048,
        )
    except Exception as e:
        print(f'[Chains] OpenAI LLM init: {e}')
        return None


# ── Output parser helpers ─────────────────────────────────────────────────────

def _parse_with_retry(parser, text, llm, original_prompt, max_retries=2):
    for attempt in range(max_retries + 1):
        try:
            result = parser.parse(text)
            return result.model_dump()
        except (OutputParserException, Exception) as e:
            if attempt == max_retries:
                return _extract_json_fallback(text, parser)
            fix_prompt = (
                f'{original_prompt}\n\n'
                f'Previous response could not be parsed. Error: {str(e)[:200]}\n'
                f'Previous: {text[:500]}\n'
                f'Please respond with ONLY valid JSON.'
            )
            try:
                resp = llm.invoke([HumanMessage(content=fix_prompt)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
            except Exception:
                break
    return None


def _extract_json_fallback(text, parser):
    import re
    try:
        text = re.sub(r'^```(?:json)?\s*', '', text, flags=re.MULTILINE)
        text = re.sub(r'\s*```$', '', text, flags=re.MULTILINE)
        s, e = text.find('{'), text.rfind('}')
        if s != -1 and e != -1:
            candidate = re.sub(r',\s*([\]}])', r'\1', text[s:e+1])
            obj       = json.loads(candidate)
            return parser.pydantic_object(**obj).model_dump()
    except Exception:
        pass
    return None


# ── Vision chain ──────────────────────────────────────────────────────────────

def call_vision_chain(prompt_text, img_bytes=None, schema=None):
    if not _LC_AVAILABLE:
        return None
    if not breaker.is_available('groq') and not breaker.is_available('gemini'):
        return None

    content = prompt_text
    if img_bytes:
        import base64
        b64     = base64.b64encode(img_bytes).decode()
        content = [
            {'type': 'text', 'text': prompt_text},
            {'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{b64}'}},
        ]

    parser          = PydanticOutputParser(pydantic_object=schema) if schema else None
    fmt             = parser.get_format_instructions() if parser else ''
    full_prompt     = f'{prompt_text}\n\n{fmt}' if fmt else prompt_text
    full_content    = (
        [{'type': 'text', 'text': full_prompt}, content[1]] if img_bytes else full_prompt
    )

    # Try Groq vision
    if breaker.is_available('groq'):
        groq = _get_groq_llm(config.GROQ_VISION)
        if groq:
            try:
                t0   = time.time()
                resp = groq.invoke([HumanMessage(content=full_content)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
                breaker.record_success('groq')
                print(f'[Chains][Groq vision] OK ({time.time()-t0:.1f}s)')
                if parser:
                    return _parse_with_retry(parser, text, groq, full_prompt)
                return {'raw': text}
            except Exception as ex:
                err = str(ex)
                print(f'[Chains][Groq vision] FAIL: {err[:120]}')
                from utils.groq_key_manager import active_key, blacklist
                key = active_key()
                if key and ('429' in err or 'rate' in err.lower()):
                    blacklist(key, 60, 'rate limit')
                breaker.record_failure('groq', auth_error=breaker.is_error_auth(err))

    # Try Gemini vision
    if breaker.is_available('gemini'):
        gemini = _get_gemini_llm()
        if gemini:
            try:
                t0   = time.time()
                resp = gemini.invoke([HumanMessage(content=full_content)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
                breaker.record_success('gemini')
                print(f'[Chains][Gemini vision] OK ({time.time()-t0:.1f}s)')
                if parser:
                    return _parse_with_retry(parser, text, gemini, full_prompt)
                return {'raw': text}
            except Exception as ex:
                err = str(ex)
                print(f'[Chains][Gemini vision] FAIL: {err[:120]}')
                from utils.gemini_key_manager import active_key, blacklist
                key = active_key()
                if key and ('429' in err or 'RESOURCE_EXHAUSTED' in err):
                    blacklist(key, 120, 'rate limit')
                breaker.record_failure('gemini', auth_error=breaker.is_error_auth(err))

    return None


# ── Text chain ────────────────────────────────────────────────────────────────

def call_text_chain(prompt_text, schema=None):
    if not _LC_AVAILABLE:
        return None

    parser      = PydanticOutputParser(pydantic_object=schema) if schema else None
    fmt         = parser.get_format_instructions() if parser else ''
    full_prompt = f'{prompt_text}\n\n{fmt}' if fmt else prompt_text

    # Groq text
    if breaker.is_available('groq'):
        groq = _get_groq_llm()
        if groq:
            try:
                t0   = time.time()
                resp = groq.invoke([HumanMessage(content=full_prompt)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
                breaker.record_success('groq')
                print(f'[Chains][Groq text] OK ({time.time()-t0:.1f}s)')
                if parser:
                    return _parse_with_retry(parser, text, groq, full_prompt)
                return {'raw': text}
            except Exception as ex:
                err = str(ex)
                print(f'[Chains][Groq text] FAIL: {err[:120]}')
                from utils.groq_key_manager import active_key, blacklist
                key = active_key()
                if key and ('429' in err or 'rate' in err.lower()):
                    blacklist(key, 60, 'rate limit')
                breaker.record_failure('groq', auth_error=breaker.is_error_auth(err))

    # Gemini text
    if breaker.is_available('gemini'):
        gemini = _get_gemini_llm()
        if gemini:
            try:
                t0   = time.time()
                resp = gemini.invoke([HumanMessage(content=full_prompt)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
                breaker.record_success('gemini')
                print(f'[Chains][Gemini text] OK ({time.time()-t0:.1f}s)')
                if parser:
                    return _parse_with_retry(parser, text, gemini, full_prompt)
                return {'raw': text}
            except Exception as ex:
                err = str(ex)
                print(f'[Chains][Gemini text] FAIL: {err[:120]}')
                from utils.gemini_key_manager import active_key, blacklist
                key = active_key()
                if key and ('429' in err or 'RESOURCE_EXHAUSTED' in err):
                    blacklist(key, 120, 'rate limit')
                breaker.record_failure('gemini', auth_error=breaker.is_error_auth(err))

    # OpenAI last resort
    if config.OPENAI_API_KEY and breaker.is_available('openai'):
        oai = _get_openai_llm()
        if oai:
            try:
                t0   = time.time()
                resp = oai.invoke([HumanMessage(content=full_prompt)])
                text = resp.content if hasattr(resp, 'content') else str(resp)
                breaker.record_success('openai')
                print(f'[Chains][OpenAI text] OK ({time.time()-t0:.1f}s)')
                if parser:
                    return _parse_with_retry(parser, text, oai, full_prompt)
                return {'raw': text}
            except Exception as ex:
                err = str(ex)
                print(f'[Chains][OpenAI text] FAIL: {err[:120]}')
                breaker.record_failure('openai', auth_error=breaker.is_error_auth(err))

    return None


# ── Convenience wrappers ──────────────────────────────────────────────────────

def extract_student_info_lc(text, img_bytes=None):
    prompt = (
        'Extract student registration details from this Kannada answer sheet. '
        'Return ALL fields in English characters only. '
        'Set college_name to null. '
        'Do NOT hallucinate — return null if uncertain. '
        'Return ONLY valid JSON.'
    )
    if img_bytes:
        return call_vision_chain(prompt, img_bytes, schema=StudentInfoSchema)
    return call_text_chain(f'{prompt}\n\nTEXT:\n{text[:2000]}', schema=StudentInfoSchema)


def extract_answers_lc(text, n, img_bytes=None):
    blank  = '{' + ','.join(f'"{i}":""' for i in range(1, n+1)) + '}'
    prompt = (
        f'Extract student Kannada answers for questions 1 to {n}. '
        f'Return ONLY JSON: {blank}'
    )
    if img_bytes:
        result = call_vision_chain(prompt, img_bytes, schema=AnswerExtractionSchema)
    else:
        result = call_text_chain(f'{prompt}\n\nTEXT:\n{text[:20000]}',
                                 schema=AnswerExtractionSchema)
    if result and 'answers' in result:
        return {int(k): str(v) for k, v in result['answers'].items() if v}
    return None


def score_with_llm(question, model_answer, student_answer, max_marks):
    prompt = (
        f'You are a FAIR Kannada language examiner.\n\n'
        f'QUESTION: {question}\n\n'
        f'MODEL ANSWER:\n{model_answer}\n\n'
        f'STUDENT ANSWER:\n{student_answer}\n\n'
        f'MAX MARKS: {max_marks}\n\n'
        'GUIDELINES:\n'
        '1. Think step-by-step, map concepts explicitly.\n'
        '2. Reward concise but correct answers.\n'
        '3. Do not penalise minor OCR/spelling errors if intent is clear.\n'
        '4. Award marks proportionally for partial concepts.\n\n'
        f'Return ONLY valid JSON with reasoning, marks_awarded (0-{max_marks}), '
        'percentage, feedback, key_concepts_matched, key_concepts_missing.'
    )
    result = call_text_chain(prompt, schema=ScoringResultSchema)
    if result:
        result['marks_awarded'] = min(float(result.get('marks_awarded', 0)), float(max_marks))
        if max_marks:
            result['percentage'] = round(result['marks_awarded'] / max_marks * 100, 2)
    return result
