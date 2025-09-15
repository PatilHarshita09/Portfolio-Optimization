from django.shortcuts import render
# from .stock_model import get_answer
import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .query_handler import get_answer 
# Create your views here.

from django.shortcuts import render

def dashboard(request):
    # result = None
    # if request.method == "POST":
    #     query = request.POST.get("query")
    #     if query:
    #         result = get_answer(query)
    return render(request, "myapp/dashboard.html",{
        "page_title": "Stock Prediction Dashboard",
        # "result": result
    })
