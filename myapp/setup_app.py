import os
import yfinance as yf
import pandas as pd
import sys
import django
from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from django.conf import settings
import shutil
import json
from langchain.docstore.document import Document
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate

# Load settings and set up Django
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "myproject.settings")
django.setup()

# Define paths and keys
persist_directory = os.path.join(os.path.dirname(__file__), "chromadbforembedding2")
openai_api_key = settings.OPENAI_API_KEY
llm = ChatOpenAI(model_name="gpt-4o-mini", temperature=0, api_key=openai_api_key)
template = """You are a financial analyst..."""
PROMPT = PromptTemplate(input_variables=["metadata", "query"], template=template)

def setup_app():
    """
    Initializes and sets up the financial data and vector database.
    This function should be run only once.
    """
    if os.path.exists(persist_directory) and os.listdir(persist_directory):
        print("Chroma DB already exists. Skipping data download and vector creation.")
        return

    # Download stock data
    it_tickers = ['TCS.NS', 'INFY.NS', 'HCLTECH.NS']
    pharma_tickers = ['CIPLA.NS', 'SUNPHARMA.NS', 'DRREDDY.NS']
    all_tickers = it_tickers + pharma_tickers
    ending_date = pd.to_datetime('today').strftime('%Y-%m-%d')
    starting_date = (pd.to_datetime('today') - pd.DateOffset(years=10)).strftime('%Y-%m-%d')

    #then I downloaded each data
    try:
        data = yf.download(all_tickers,start=starting_date,end=ending_date)
        if data.empty:
            print("unable to get data")
            raise ValueError("Unable to download financial data from yfinance.")
        else:
            print("successfully downloaded data")
    except Exception as e:
        print('an error occured: \n',e)

    # Here I made he data suitable for accurate result using Adj_close so that if any event occurs and if there is sudden changes in the stock value it will get equlize
    if not data.empty:
        Adj_close_df =pd.DataFrame()

        # financial_statements = pd.DataFrame()
        # balance_sheet
        for ticker in all_tickers:
            try:
                data = yf.download(ticker,start=starting_date,end=ending_date)
                Adj_close_df[ticker] = data['Close'][ticker]
                if data.empty:
                    print("unable to get data")
                else:
                    print(f"successfully downloaded data for {ticker}")
            except Exception as e:
                print('an error occured: \n',e)

    print(Adj_close_df)

    # I looped on each ticker object to gather information about company, recent news,recommendation using ticker object.
    vector_db_data =[]
    for ticker in all_tickers:
        try:
            #ticker obj for curr stock
            ticker_object = yf.Ticker(ticker)
            ticker_historical_prices = Adj_close_df[ticker].to_json()

            # current info & recommendation of ticker
            info = ticker_object.info
            news = ticker_object.news
            recommendations = ticker_object.recommendations
            stock_data = {
                "ticker": ticker,
                "sector": info.get('sector', 'N/A'),
                "long_name": info.get('longName', 'N/A'),

                # Adj Close
                "historical_adj_close": ticker_historical_prices,

                #  fundamental data
                "fundamental_data": {
                    "P/E Ratio": info.get('forwardPE'),
                    "Market Cap": info.get('marketCap'),
                    "Dividend Yield": info.get('dividendYield'),
                    "Beta": info.get('beta'),
                    "52 Week High": info.get('fiftyTwoWeekHigh')
                },

                "news": news,
                "analyst_recommendations": recommendations.to_json() if recommendations is not None else None
            }
            print(stock_data)
            vector_db_data.append(stock_data)

        except Exception as e:
            print(f"\nAn error occurred while getting data for {ticker}: {e}")

    #created a separate json file
    with open('financial_data_full.json', 'w') as f:
        json.dump(vector_db_data, f, indent=4)

    with open('financial_data_full.json', 'r') as f:
                json_data = json.load(f)

    df = pd.DataFrame(json_data)

    print(df.shape)



    #  document for loading it into vector db
    documents = []
    for item in json_data:
        content = (
            f"Ticker: {item['ticker']}\n"
            f"Long Name: {item['long_name']}\n"
            f"Sector: {item['sector']}\n"
            f"Fundamental Data: {json.dumps(item['fundamental_data'])}\n"
            f"News: {json.dumps(item['news'])}\n"
            f"Analyst Recommendations: {item['analyst_recommendations']}"
        )
        doc = Document(
            page_content=content,
            metadata={
                "ticker": item['ticker'],
                "source": "yfinance_data",
                "long_name": item['long_name'],
                "historical_adj_close": item['historical_adj_close'] # Store the full data here for retrieval
            }
        )
        documents.append(doc)
    print(f"Created {len(documents)} Document objects.")


    #  vector database
    openai_embeddings = OpenAIEmbeddings(model="text-embedding-3-large", api_key=openai_api_key)
    print(f"Creating new Chroma DB at {persist_directory}")
    Chroma.from_documents(
        documents=documents,
        collection_name="portfolio-optimization",
        embedding=OpenAIEmbeddings(model="text-embedding-3-large", api_key=openai_api_key),
        persist_directory=persist_directory
    )
    print("Chroma DB created and persisted.")

if __name__ == "__main__":
    setup_app()
    print("Setup complete. You can now run your query processing script.")