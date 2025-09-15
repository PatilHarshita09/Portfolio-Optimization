import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from ..query_handler import get_answer 
import json
@csrf_exempt
def get_prediction(request):
    if request.method == 'POST':
        try:
            
            data = json.loads(request.body)
            query = data.get('query')

            if not query:
                return JsonResponse({'error': 'Query not provided'}, status=400)

            
            raw_response = get_answer(query)
            if "__raw_output__" in raw_response:
                return JsonResponse({
                    "error": "Could not parse LLM JSON, returning raw output",
                    "raw_output":raw_response["__raw_output__"],
                    "parse_error": raw_response.get("__parse_error__")
                }, status=200)
            response_data = {
                "return_value": raw_response.get("return_value", ""),
                "confidence": raw_response.get("confidence", ""),
                "reasoning": raw_response.get("reasoning", {})  # always dict
            }
            print("raw-response-->",response_data)
            return JsonResponse(response_data, status=200)
            # try:
            #     parsed = json.loads(raw_response)   # ensure LLM gives valid JSON
            #     response_data = {
            #         "return_value": parsed.get("return_value", ""),
            #         "reason": parsed.get("reasoning", {})
            #     }
            # except json.JSONDecodeError:
            #     # fallback if LLM didn't return JSON
            #     response_data = {
            #         "return_value": "",
            #         "reason": raw_response.strip()
            #     }
            #-----------
            # # Parse the string response to separate the value and reason
            # parts = raw_response.split('reason:', 1)
            # return_value = parts[0].replace('return value:', '').strip()
            # reason = parts[1].strip() if len(parts) > 1 else ''

            # Return a structured JSON response
            # response_data = {
            #     'return_value': return_value,
            #     'reason': reason
            # }
            #-----------
            # print(response_data)
            # return JsonResponse(response_data)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON in request body'}, status=400)
    
    # Return an error for any other HTTP method
    return JsonResponse({'error': 'Only POST requests are supported'}, status=405)