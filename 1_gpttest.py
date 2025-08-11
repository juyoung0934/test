import os
from dotenv import load_dotenv
import google.generativeai as genai
from typing import Optional
import sys


def read_api_key_from_file(file_path: str) -> Optional[str]:
    if os.path.isfile(file_path):
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                key = f.read().strip()
                return key or None
        except Exception:
            return None
    return None


def get_script_dir() -> str:
    try:
        return os.path.dirname(os.path.abspath(__file__))
    except Exception:
        return os.getcwd()


def load_env_files() -> None:
    # 현재 작업 디렉터리와 스크립트 디렉터리의 .env를 순서대로 로드
    load_dotenv()  # 기본: CWD의 .env
    script_dir = get_script_dir()
    script_env = os.path.join(script_dir, ".env")
    if os.path.isfile(script_env):
        load_dotenv(dotenv_path=script_env, override=False)


def _set_ca_env_vars(ca_path: str) -> None:
    os.environ.setdefault("SSL_CERT_FILE", ca_path)
    os.environ.setdefault("REQUESTS_CA_BUNDLE", ca_path)
    os.environ.setdefault("GRPC_DEFAULT_SSL_ROOTS_FILE_PATH", ca_path)


def configure_custom_ca_bundle() -> None:
    # 기업 프록시/사내 CA로 인해 인증서 오류가 발생할 수 있어, 사용자 지정 CA 번들을 자동 설정합니다.
    script_dir = get_script_dir()

    # 1) 우선순위: 환경변수 CA_BUNDLE > 스크립트 폴더의 ca-bundle.pem > company-ca.pem
    candidate_paths = [
        os.getenv("CA_BUNDLE"),
        os.path.join(script_dir, "ca-bundle.pem"),
        os.path.join(script_dir, "company-ca.pem"),
    ]
    for path in candidate_paths:
        if path and os.path.isfile(path):
            _set_ca_env_vars(path)
            print(f"사용자 지정 인증서 번들을 사용합니다: {path}")
            return

    # 2) Windows에서 wincertstore로 시스템 신뢰 저장소 → PEM 번들 생성 시도
    if sys.platform.startswith("win"):
        try:
            import wincertstore  # type: ignore

            pem_path = os.path.join(script_dir, "windows-root-ca-bundle.pem")
            with wincertstore.CertSystemStore("ROOT") as store, open(
                pem_path, "w", encoding="utf-8"
            ) as pem:
                for cert in store.itercerts(usage=wincertstore.SERVER_AUTH):
                    pem.write(cert.get_pem())
            _set_ca_env_vars(pem_path)
            print(f"Windows 신뢰 저장소에서 CA 번들을 생성했습니다: {pem_path}")
            return
        except ImportError:
            print(
                "wincertstore 패키지가 없어 Windows 신뢰 저장소를 읽지 못했습니다. 실행 전 'uv add wincertstore'를 권장합니다."
            )
        except Exception as e:
            print(f"Windows CA 번들 생성에 실패했습니다: {e}")

    # 3) 마지막으로 certifi 경로를 gRPC에 명시 (일반 공개 루트만 포함)
    try:
        import certifi  # type: ignore

        certifi_path = certifi.where()
        _set_ca_env_vars(certifi_path)
        print(f"기본 공개 루트(certifi)를 사용합니다: {certifi_path}")
    except Exception:
        pass


def ask_api_key_and_save(save_path: str) -> Optional[str]:
    print("API 키를 찾을 수 없습니다. 콘솔에 API 키를 입력하면 파일에 저장합니다.")
    print(f"입력한 키는 '{save_path}' 파일에 저장됩니다.")
    api_key = input("API 키를 입력하세요: ").strip()
    if not api_key:
        return None
    try:
        with open(save_path, "w", encoding="utf-8") as f:
            f.write(api_key)
        return api_key
    except Exception:
        return api_key  # 저장 실패 시에도 메모리 상 키는 반환


def get_api_key() -> str:
    load_env_files()

    script_dir = get_script_dir()
    cwd = os.getcwd()

    # 1) 스크립트 폴더의 API_KEY 파일 우선
    file_key = read_api_key_from_file(os.path.join(script_dir, "API_KEY"))
    if file_key:
        return file_key

    # 2) 현재 작업 폴더의 API_KEY 파일
    file_key = read_api_key_from_file(os.path.join(cwd, "API_KEY"))
    if file_key:
        return file_key

    # 3) 환경변수들
    env_key = (
        os.getenv("GEMINI_API_KEY")
        or os.getenv("GOOGLE_API_KEY")
        or os.getenv("GENAI_API_KEY")
    )
    if env_key:
        return env_key

    # 4) 마지막 수단: 사용자에게 키를 입력받고 스크립트 폴더에 저장
    prompted_key = ask_api_key_and_save(os.path.join(script_dir, "API_KEY"))
    if prompted_key:
        return prompted_key

    raise RuntimeError(
        "API 키를 찾을 수 없습니다. 이 폴더의 'API_KEY' 파일에 키를 넣거나, .env에 GEMINI_API_KEY를 설정하세요."
    )


def print_response_text(response) -> None:
    output_text = getattr(response, "text", None)
    if not output_text and getattr(response, "candidates", None):
        first = response.candidates[0]
        if getattr(first, "content", None) and getattr(first.content, "parts", None):
            part = first.content.parts[0]
            output_text = getattr(part, "text", None)

    print(output_text or "응답에서 텍스트를 찾지 못했습니다.")


def main() -> None:
    try:
        # 인증서 번들 자동 설정 (있을 때만). Windows면 wincertstore로 자동 생성 시도
        configure_custom_ca_bundle()

        genai.configure(api_key=get_api_key())
        model = genai.GenerativeModel("gemini-1.5-flash")

        print("질문을 입력하세요. 종료하려면 q 또는 quit 또는 exit 입력.")
        while True:
            user_input = input("> ").strip()
            if user_input.lower() in {"q", "quit", "exit"}:
                break
            if not user_input:
                continue
            try:
                response = model.generate_content(user_input)
                print_response_text(response)
            except Exception as inner_exc:
                print(f"요청 중 오류가 발생했습니다: {inner_exc}")
    except Exception as exc:
        print(f"초기화 중 오류가 발생했습니다: {exc}")


if __name__ == "__main__":
    main()