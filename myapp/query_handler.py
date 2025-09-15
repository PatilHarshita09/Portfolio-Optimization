import yfinance as yf
import pandas as pd
from langchain_chroma import Chroma
import os
import sys
import django
import json,os,shutil
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain
from langchain_openai import OpenAIEmbeddings
from langchain.docstore.document import Document
# from langchain_openai import OpenAI
from langchain_openai import ChatOpenAI
from django.conf import settings

import re, json

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")
django.setup()
persist_directory = os.path.join(os.path.dirname(__file__), "chromadbforembedding2")


hf_api_key = settings.HF_TOKEN
openai_api_key = settings.OPENAI_API_KEY
print(openai_api_key)

langchain_vector_db = None
qa_chain = None


def _extract_json(text: str) -> str:
    """Find the first {...} block in the text and return it, strip code fences."""
    if not text:
        raise ValueError("Empty text")
    # remove common code fences
    text = re.sub(r"```(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text, flags=re.IGNORECASE)
    # find first JSON object boundaries
    first = text.find("{")
    last = text.rfind("}")
    if first == -1 or last == -1 or last < first:
        raise ValueError("No JSON object found")
    return text[first:last+1]

def _parse_llm_json(raw_text: str):
    """Attempt to extract and parse JSON, with fallback returning raw text."""
    try:
        json_text = _extract_json(raw_text)
        return json.loads(json_text)
    except Exception as e:
        # fallback: return raw output so the caller can handle it
        return {"__raw_output__": raw_text, "__parse_error__": str(e)}


#using chat model of openai
llm = ChatOpenAI(model_name="gpt-4o-mini",temperature=0,api_key=openai_api_key)

template = """
You are a financial analyst. Use the provided historical data of past 10 years,
current news and fundamental data to predict a return value after/on the given time period.
If you cannot find the relevant information in the provided context, say so.

Context:
{metadata}

Question:
{query}

Task:
1. Estimate the projected return (numerical value in INR).
2. Provide detailed reasoning step-by-step (historical, fundamentals, news, analyst recommendations, risks).
3. Summarize the overall prediction and include a confidence level.

IMPORTANT: Respond with valid JSON only — no extra commentary.

Answer format (JSON only, no extra text). Use this exact structure:
{{
  "return_value": "<number> INR",
  "confidence": "<High|Medium|Low>",
  "reasoning": {{
    "historical_trends": "...",
    "fundamentals": "...",
    "news": "...",
    "analyst_recommendations": "...",
    "risks": "...",
    "conclusion": "..."
  }}
}}

"""
PROMPT =  PromptTemplate(
    input_variables=["metadata", "query"],template=template
)
print(PROMPT)


#Funtion to remove the duplicate documents retrieved from the rag
def remove_duplicates(document):
  seen = set()
  unique_docs = []
  for doc in document:
    identifier = (doc.page_content, tuple(sorted(doc.metadata.items())))
    if identifier not in seen:
            seen.add(identifier)
            unique_docs.append(doc)
  return unique_docs



#switched to llmchain which is lightweight, to provide answer based on rag input and prompt template
qa_chain = LLMChain(llm=llm, prompt=PROMPT)

"""Function to do rag search and formating the result to pass to llm"""

def get_answer(query):
    #------RAG SEARCH based on user query----
    global langchain_vector_db, qa_chain
    if not langchain_vector_db:
        print("Initializing vector database and models...")
        persist_directory = os.path.join(os.path.dirname(__file__), "chromadbforembedding2")
        openai_api_key = settings.OPENAI_API_KEY
        openai_embeddings = OpenAIEmbeddings(model="text-embedding-3-large", api_key=openai_api_key)
        

        langchain_vector_db = Chroma(
            # documents=documents,
            collection_name="portfolio-optimization",
            embedding_function=openai_embeddings,
            persist_directory=persist_directory
        )

        llm = ChatOpenAI(model_name="gpt-4o-mini", temperature=0, api_key=openai_api_key)
        template = """You are a financial analyst. Use the provided historical data..."""
        #PROMPT = PromptTemplate(input_variables=["metadata", "query"], template=template)
        qa_chain = LLMChain(llm=llm, prompt=PROMPT)
        print("Initialization complete.")
    # print(raw_docs)
    raw_docs = langchain_vector_db.as_retriever(search_kwargs={"k": 3}).get_relevant_documents(query)
    unique_docs = remove_duplicates(raw_docs)

    context_list = []
    for doc in unique_docs:
        ticker = doc.metadata.get('ticker', 'N/A')
        long_name = doc.metadata.get('long_name', 'N/A')
        historical_adj_close = doc.metadata.get('historical_adj_close', '{}')

        # ----I Combine different parts,to create readable format for the LLM---
        context_string = f"Ticker: {ticker}\nLong Name: {long_name}\n"
        context_string += f"Document Content: {doc.page_content}\n"
        context_string += f"Historical Adjusted Close Prices: {historical_adj_close}\n"

        context_list.append(context_string)


    formatted_context = "\n---\n".join(context_list)
    print(type(formatted_context))


    #----GENERATING THE ANSWER USING LLM----
    answer = qa_chain.invoke({
    "query": query,
    "metadata": formatted_context
    })

    if isinstance(answer, dict):
        raw_text = answer.get("text") or next(iter(answer.values()))
    else:
        raw_text = str(answer)

    parsed = _parse_llm_json(raw_text)
    print(parsed)
    return parsed
    # return answer['text']

if __name__ == "__main__":
    queries = [
        "currently I have 1000 INR, I want to invest 50% in HCLTECH and 50% in TCS, what is the value of return after 3 years"
    ]
    for q in queries:
        response = get_answer(q)
        print(f"Query: {q}")
        print(f"Response: {response}")
        print("-" * 20)
