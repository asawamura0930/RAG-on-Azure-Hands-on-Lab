import os
import json
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from openai import AzureOpenAI
from pydantic import BaseModel, Field
from starlette import status

from swagger.model.chat_response import ChatResponse
from service.aoai_service import get_embedding_from_query, rewrite_query, generate_answer, chat

from service.ai_search_service import search_fulltext, search_vector


load_dotenv()


app = FastAPI(
    title="Simple API",
    description="API for Cloud Workshop Simple App",
    version="1.0.0",
)

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


class FamilyMember(BaseModel):
    name: str = Field(default="", max_length=40)
    age: str = Field(default="", max_length=30)
    health_notes: str = Field(default="", max_length=300)


class MealPlanRequest(BaseModel):
    family_members: list[FamilyMember] = Field(min_length=1, max_length=12)
    allergies: str = Field(default="", max_length=500)
    avoid_foods: str = Field(default="", max_length=500)
    preferences: str = Field(default="", max_length=500)
    budget: str = Field(default="", max_length=100)
    cooking_time: str = Field(default="", max_length=100)


@app.get("/", include_in_schema=False)
def get_homepage():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health")
def get_health():
    """
    ヘルスチェックエンドポイント。

    Returns:
        dict: アプリケーションのステータスを含む辞書。
    """
    return {"status": "ok"}


@app.post("/meal-plan")
def create_meal_plan(request: MealPlanRequest):
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")

    if not all((endpoint, api_key, api_version, deployment)):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="献立生成の設定がありません。管理者にお問い合わせください。",
        )

    client = AzureOpenAI(
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=api_version,
    )
    household = request.model_dump()
    try:
        response = client.chat.completions.create(
            model=deployment,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "あなたは家庭向けの献立作成アシスタントです。"
                        "日本語で、指定された家族に合わせて7日分の朝食・昼食・夕食を作成します。"
                        "アレルギー食材は料理と食材のすべてから除外し、代替食材を使います。"
                        "体調情報から診断や治療を行わず、特別な食事制限は医療専門家への相談を促します。"
                        "出力は指定形式のJSONのみとし、daysは必ず7項目にしてください。"
                        "各日のキーはday, breakfast, lunch, dinner, noteです。"
                        "各料理は短い文字列にしてください。"
                    ),
                },
                {
                    "role": "user",
                    "content": json.dumps(household, ensure_ascii=False),
                },
            ],
            response_format={"type": "json_object"},
        )
        content = response.choices[0].message.content
        meal_plan = json.loads(content or "{}")
        days = meal_plan.get("days")
        if not isinstance(days, list) or len(days) != 7:
            raise ValueError("The generated meal plan must contain seven days.")
        return meal_plan
    except Exception as error:
        if isinstance(error, (json.JSONDecodeError, ValueError)):
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="献立を作成できませんでした。もう一度お試しください。",
            ) from error
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="献立生成サービスに接続できません。時間をおいて再度お試しください。",
        ) from error


@app.get(
    "/chat",
    responses={
        status.HTTP_200_OK: {
            "description": "Successful Response",
            "model": ChatResponse,
        },
    }
)
def chat_handler(query: str):
    """
    クエリを処理し、回答を返すチャットエンドポイント。

    Args:
        query (str): 処理するクエリ文字列。

    Returns:
        dict: クエリに対する回答を含む辞書。
    """
    answer = chat(query)
    return {"answer": answer}


@app.get("/search/fulltext", responses={200: {"description": "Successful Response", "content": {"application/json": {"example": {"summary": "Azure OpenAI Service は、OpenAI の強力な言語モデル（GPT-4o、GPT-4 Turbo、GPT-3.5-Turbo など）にアクセスできるサービスです。これにより、コンテンツ生成や自然言語処理、翻訳などのタスクに使用できます。また、REST API、Python SDK、Azure OpenAI Studio を通じて接続が可能です。", "additional_info": "Azure OpenAI では、プロンプトと入力候補を利用して、ユーザーが入力したテキストに応じたテキスト出力を生成します。モデルの設定やデプロイは、Azureのインターフェースを利用して行うことができます。", "source": "出典: [Azure OpenAI Service Documentation]"}}}}})
def search_fulltext_handler(query: str):
    """
    クエリを処理し、書き換え、検索を実行し、回答を生成する
    フルテキスト検索エンドポイント。

    Args:
        query (str): 処理するクエリ文字列。

    Returns:
        dict: クエリに対する回答を含む辞書。
    """
    rewritten_query = rewrite_query(query)
    search_results = search_fulltext(rewritten_query)
    answer = generate_answer(query, search_results)
    return {"answer": answer}


@app.get("/search/vector", responses={200: {"description": "Successful Response", "content": {"application/json": {"example": {"summary": "Azure OpenAI Service は、OpenAI の強力な言語モデル（GPT-4o、GPT-4 Turbo、GPT-3.5-Turbo など）にアクセスできるサービスです。これにより、コンテンツ生成や自然言語処理、翻訳などのタスクに使用できます。また、REST API、Python SDK、Azure OpenAI Studio を通じて接続が可能です。", "additional_info": "Azure OpenAI では、プロンプトと入力候補を利用して、ユーザーが入力したテキストに応じたテキスト出力を生成します。モデルの設定やデプロイは、Azureのインターフェースを利用して行うことができます。", "source": "出典: [Azure OpenAI Service Documentation]"}}}}})
def search_vector_handler(query: str):
    """
    ベクトルを処理し、検索を実行し、回答を生成する
    ベクトル検索エンドポイント。

    Args:
        query (str): 処理するクエリ文字列。

    Returns:
        dict: クエリに対する回答を含む辞書。
    """
    rewritten_query = rewrite_query(query)
    vector = get_embedding_from_query(rewritten_query)
    search_results = search_vector(vector)
    print("search_results", search_results)  # AI Search により返却された回答を確認するために追加
    answer = generate_answer(query, search_results)
    return {"answer": answer}


@app.get("/openapi.json")
def get_open_api_endpoint():
    """
    OpenAPIエンドポイントを取得します。

    このエンドポイントは、Simple APIのOpenAPI仕様を返します。

    Returns:
        dict: OpenAPI仕様。
    """
    return get_openapi(
        title="Simple API",
        version="1.0.0",
        openapi_version="3.0.3",
        description="API for Cloud Workshop Simple App",
        routes=app.routes,
    )


@app.get("/docs", include_in_schema=False)
def get_swagger_documentation():
    """
    Swagger UI ドキュメントを取得します。

    このエンドポイントは、Swagger UI を返します。

    Returns:
        HTMLResponse: Swagger UIのHTMLコンテンツ。
    """
    return get_swagger_ui_html(openapi_url="/openapi.json", title="Simple API Docs")