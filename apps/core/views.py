from django.shortcuts import render
from django.http import JsonResponse

def home(request):
    return render(request, "core/home.html")

def health(request):
    return JsonResponse({"status": "ok", "version": "0.1.0"})
