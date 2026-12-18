from django.db.models import Q, Count
from django.shortcuts import get_object_or_404, render

from .models import District, Parking

def parking_list(request):
    query = request.GET.get("q", "").strip()[:100]
    parkings = Parking.objects.select_related("district").annotate(
        total=Count("spots"),
        free=Count("spots", filter=Q(spots__occupancy="FREE")),
    )
    if query:
        parkings = parkings.filter(Q(name__icontains=query) | Q(address__icontains=query) | Q(district__name__icontains=query))
    districts = District.objects.filter(name__icontains=query) if query else District.objects.none()
    return render(request, "parkings/list.html", {"parkings": parkings, "districts": districts, "query": query})

def parking_detail(request, pk):
    parking = get_object_or_404(Parking.objects.select_related("district").prefetch_related("spots"), pk=pk)
    return render(request, "parkings/detail.html", {"parking": parking})
