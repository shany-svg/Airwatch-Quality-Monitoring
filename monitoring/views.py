import csv
from io import BytesIO
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.paginator import Paginator
from django.db import models
from django.db.models import Avg, Max, Min, Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

from .models import AlarmLog, SensorNode, SensorReading, SystemSetting
from .forms import SensorNodeForm, SystemSettingForm
from .services import process_reading_alarms


def is_administrator(user):
    return user.is_superuser or user.groups.filter(name="Administrator").exists()


def refresh_node_statuses():
    now = timezone.now()
    for node in SensorNode.objects.filter(is_active=True):
        status = node.communication_status()
        if node.status != status:
            node.status = status
            node.save(update_fields=["status", "updated_at"])
            if status == "Offline":
                existing = node.alarms.filter(alarm_type="Node offline", is_resolved=False).first()
                if not existing:
                    AlarmLog.objects.create(
                        sensor_node=node,
                        alarm_type="Node offline",
                        message="The sensor node has not communicated recently.",
                        sensor_value=node.node_id,
                        severity="WARNING",
                    )


@login_required
def dashboard(request):
    refresh_node_statuses()
    nodes = SensorNode.objects.filter(is_active=True).prefetch_related("readings").annotate(
        active_alarm_count=Count("alarms", filter=Q(alarms__is_resolved=False))
    )
    latest = SensorReading.objects.order_by("-recorded_at")
    recent = latest.filter(recorded_at__gte=timezone.now() - timedelta(minutes=5))
    if latest.exists():
        totals = recent.aggregate(
            temperature=Avg("temperature"), humidity=Avg("humidity"), aqi=Avg("aqi"),
            eco2=Avg("eco2"), tvoc=Avg("tvoc"),
        )
    else:
        totals = {key: None for key in ("temperature", "humidity", "aqi", "eco2", "tvoc")}
    trend_readings = list(latest[:24])
    trend_readings.reverse()
    chart_data = {
        "labels": [reading.recorded_at.strftime("%H:%M") for reading in trend_readings],
        "temperature": [reading.temperature for reading in trend_readings],
        "humidity": [reading.humidity for reading in trend_readings],
        "aqi": [reading.aqi for reading in trend_readings],
    }
    recent_dangerous = recent.filter(air_quality_status="DANGEROUS").count()
    recent_warning = recent.filter(air_quality_status="WARNING").count()
    recent_count = recent.count()
    health_score = 100
    if recent_count:
        health_score = max(0, round(100 - ((recent_dangerous * 18 + recent_warning * 8) / recent_count)))
    health_label = "Good" if health_score >= 80 else "Fair" if health_score >= 60 else "Poor"
    context = {
        "nodes": nodes,
        "total_nodes": nodes.count(),
        "online_nodes": nodes.filter(status="Online").count(),
        "warning_nodes": nodes.filter(status="Warning").count(),
        "offline_nodes": nodes.filter(status="Offline").count(),
        "active_alarms": AlarmLog.objects.filter(is_resolved=False).count(),
        "totals": totals,
        "chart_data": chart_data,
        "active_alarm_items": AlarmLog.objects.filter(is_resolved=False).select_related("sensor_node")[:5],
        "communication_nodes": nodes,
        "health_score": health_score,
        "health_label": health_label,
        "refresh_interval": (SystemSetting.objects.first().dashboard_refresh_interval if SystemSetting.objects.first() else 5),
    }
    return render(request, "monitoring/dashboard.html", context)


@login_required
def dashboard_live(request):
    refresh_node_statuses()
    nodes = SensorNode.objects.filter(is_active=True).prefetch_related("readings")
    latest = SensorReading.objects.order_by("-recorded_at")
    recent = latest.filter(recorded_at__gte=timezone.now() - timedelta(minutes=5))
    totals = recent.aggregate(
        temperature=Avg("temperature"), humidity=Avg("humidity"), aqi=Avg("aqi"),
        eco2=Avg("eco2"), tvoc=Avg("tvoc"),
    )
    trend_readings = list(latest[:24])
    trend_readings.reverse()
    recent_dangerous = recent.filter(air_quality_status="DANGEROUS").count()
    recent_warning = recent.filter(air_quality_status="WARNING").count()
    recent_count = recent.count()
    health_score = 100
    if recent_count:
        health_score = max(0, round(100 - ((recent_dangerous * 18 + recent_warning * 8) / recent_count)))
    active_alarm_items = AlarmLog.objects.filter(is_resolved=False).select_related("sensor_node")[:5]
    node_payload = []
    for node in nodes:
        reading = node.readings.first()
        active_alarm_count = node.alarms.filter(is_resolved=False).count()
        node_payload.append({
            "node_id": node.node_id,
            "status": node.communication_status(),
            "last_seen": node.last_seen.isoformat() if node.last_seen else None,
            "active_alarm_count": active_alarm_count,
            "reading": {
                "temperature": reading.temperature,
                "humidity": reading.humidity,
                "aqi": reading.aqi,
                "eco2": reading.eco2,
                "tvoc": reading.tvoc,
                "air_quality_status": reading.air_quality_status,
                "is_simulated": reading.is_simulated,
            } if reading else None,
        })
    return JsonResponse({
        "total_nodes": nodes.count(),
        "online_nodes": sum(node["status"] == "Online" for node in node_payload),
        "warning_nodes": sum(node["status"] == "Warning" for node in node_payload),
        "offline_nodes": sum(node["status"] == "Offline" for node in node_payload),
        "active_alarms": AlarmLog.objects.filter(is_resolved=False).count(),
        "totals": {key: value for key, value in totals.items()},
        "nodes": node_payload,
        "chart": {
            "labels": [reading.recorded_at.strftime("%H:%M") for reading in trend_readings],
            "temperature": [reading.temperature for reading in trend_readings],
            "humidity": [reading.humidity for reading in trend_readings],
        },
        "health_score": health_score,
        "health_label": "Good" if health_score >= 80 else "Fair" if health_score >= 60 else "Poor",
        "alarms": [{
            "node_id": alarm.sensor_node.node_id,
            "alarm_type": alarm.alarm_type,
            "severity": alarm.severity,
            "message": alarm.message,
            "created_at": alarm.created_at.strftime("%d %b, %H:%M"),
        } for alarm in active_alarm_items],
    })


@login_required
def node_list(request):
    return render(request, "monitoring/node_list.html", {"nodes": SensorNode.objects.all()})


@user_passes_test(is_administrator)
def node_create(request):
    form = SensorNodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Sensor node created.")
        return redirect("node_list")
    return render(request, "monitoring/node_form.html", {"form": form, "title": "Add sensor node"})


@user_passes_test(is_administrator)
def node_edit(request, pk):
    node = get_object_or_404(SensorNode, pk=pk)
    form = SensorNodeForm(request.POST or None, instance=node)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Sensor node updated.")
        return redirect("node_list")
    return render(request, "monitoring/node_form.html", {"form": form, "title": "Edit sensor node"})


@user_passes_test(is_administrator)
def node_delete(request, pk):
    node = get_object_or_404(SensorNode, pk=pk)
    if request.method == "POST":
        node.delete()
        messages.success(request, "Sensor node deleted.")
        return redirect("node_list")
    return render(request, "monitoring/node_confirm_delete.html", {"node": node})


@login_required
def node_detail(request, pk):
    node = get_object_or_404(SensorNode, pk=pk)
    preset = request.GET.get("range", "7")
    start_param = request.GET.get("start")
    end_param = request.GET.get("end")
    if start_param:
        start = timezone.datetime.strptime(start_param, "%Y-%m-%d")
        start = timezone.make_aware(start)
    elif preset == "today":
        start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    elif preset == "30":
        start = timezone.now() - timedelta(days=30)
    else:
        start = timezone.now() - timedelta(days=7)
    readings = node.readings.filter(recorded_at__gte=start)
    if end_param:
        end = timezone.datetime.strptime(end_param, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        readings = readings.filter(recorded_at__lte=timezone.make_aware(end))
    readings = readings.order_by("recorded_at")
    chart_data = {
        "labels": [r.recorded_at.strftime("%Y-%m-%d %H:%M") for r in readings],
        "temperature": [r.temperature for r in readings],
        "humidity": [r.humidity for r in readings],
        "aqi": [r.aqi for r in readings],
        "eco2": [r.eco2 for r in readings],
        "tvoc": [r.tvoc for r in readings],
    }
    latest = node.readings.first()
    context = {"node": node, "latest": latest, "chart_data": chart_data,
               "alarms": node.alarms.all()[:50], "status": node.communication_status()}
    return render(request, "monitoring/node_detail.html", context)


@login_required
def sensor_history(request):
    readings = SensorReading.objects.select_related("sensor_node").all()
    node_id = request.GET.get("node")
    location = request.GET.get("location")
    status = request.GET.get("status")
    aqi = request.GET.get("aqi")
    eco2 = request.GET.get("eco2")
    tvoc = request.GET.get("tvoc")
    start = request.GET.get("start")
    end = request.GET.get("end")
    sort = request.GET.get("sort", "-recorded_at")
    if node_id:
        readings = readings.filter(sensor_node_id=node_id)
    if location:
        readings = readings.filter(sensor_node__location__icontains=location)
    if status:
        readings = readings.filter(air_quality_status=status)
    if aqi:
        readings = readings.filter(aqi=aqi)
    if eco2:
        readings = readings.filter(eco2__gte=eco2)
    if tvoc:
        readings = readings.filter(tvoc__gte=tvoc)
    if start:
        readings = readings.filter(recorded_at__date__gte=start)
    if end:
        readings = readings.filter(recorded_at__date__lte=end)
    if sort not in ("recorded_at", "-recorded_at", "temperature", "-temperature", "aqi", "-aqi"):
        sort = "-recorded_at"
    readings = readings.order_by(sort)
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="sensor_history.csv"'
        writer = csv.writer(response)
        writer.writerow(["Node", "Location", "Temperature", "Humidity", "AQI", "eCO2", "TVOC", "Status", "Recorded", "Simulated"])
        for r in readings:
            writer.writerow([r.sensor_node.node_id, r.sensor_node.location, r.temperature, r.humidity, r.aqi, r.eco2, r.tvoc, r.air_quality_status, r.recorded_at, r.is_simulated])
        return response
    page = Paginator(readings, 25).get_page(request.GET.get("page"))
    return render(request, "monitoring/sensor_history.html", {"page": page, "nodes": SensorNode.objects.all()})


@login_required
def alarm_list(request):
    alarms = AlarmLog.objects.select_related("sensor_node", "resolved_by").all()
    active = alarms.filter(is_resolved=False)
    resolved = alarms.filter(is_resolved=True)
    return render(request, "monitoring/alarm_list.html", {"active": active, "resolved": resolved})


@login_required
def resolve_alarm(request, pk):
    alarm = get_object_or_404(AlarmLog, pk=pk)
    if not (request.user.is_superuser or request.user.groups.filter(name__in=["Administrator", "Staff"]).exists()):
        return JsonResponse({"error": "Permission denied"}, status=403)
    if request.method == "POST":
        alarm.is_resolved = True
        alarm.resolved_at = timezone.now()
        alarm.resolved_by = request.user
        alarm.save()
        messages.success(request, "Alarm resolved.")
    return redirect("alarm_list")


@login_required
def reports(request):
    readings = SensorReading.objects.select_related("sensor_node").all()
    node_id = request.GET.get("node")
    start = request.GET.get("start")
    end = request.GET.get("end")
    if node_id:
        readings = readings.filter(sensor_node_id=node_id)
    if start:
        readings = readings.filter(recorded_at__date__gte=start)
    if end:
        readings = readings.filter(recorded_at__date__lte=end)
    averages = readings.aggregate(temp=Avg("temperature"), humidity=Avg("humidity"), aqi=Avg("aqi"), eco2=Avg("eco2"), tvoc=Avg("tvoc"))
    maxima = readings.aggregate(temp=Max("temperature"), humidity=Max("humidity"), aqi=Max("aqi"), eco2=Max("eco2"), tvoc=Max("tvoc"))
    minima = readings.aggregate(temp=Min("temperature"), humidity=Min("humidity"), aqi=Min("aqi"), eco2=Min("eco2"), tvoc=Min("tvoc"))
    counts = readings.aggregate(warning=Count("id", filter=models.Q(air_quality_status="WARNING")), dangerous=Count("id", filter=models.Q(air_quality_status="DANGEROUS")))
    if request.GET.get("export") == "csv":
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="air_quality_report.csv"'
        writer = csv.writer(response)
        writer.writerow(["Metric", "Average", "Maximum", "Minimum"])
        for key in ("temp", "humidity", "aqi", "eco2", "tvoc"):
            writer.writerow([key, averages[key], maxima[key], minima[key]])
        writer.writerow(["Warning readings", counts["warning"], "", ""])
        writer.writerow(["Dangerous readings", counts["dangerous"], "", ""])
        return response
    if request.GET.get("export") == "pdf":
        buffer = BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=letter)
        pdf.setTitle("Indoor Air Quality Report")
        pdf.drawString(50, 750, "Indoor Air Quality Report")
        y = 720
        labels = {"temp": "Temperature (C)", "humidity": "Humidity (%)", "aqi": "AQI", "eco2": "eCO2 (ppm)", "tvoc": "TVOC (ppb)"}
        pdf.drawString(50, y, "Metric | Average | Maximum | Minimum")
        y -= 24
        for key, label in labels.items():
            pdf.drawString(
                50,
                y,
                f"{label} | {averages[key] or '--'} | {maxima[key] or '--'} | {minima[key] or '--'}",
            )
            y -= 20
        pdf.drawString(50, y - 10, f"Warning readings: {counts['warning']}")
        pdf.drawString(50, y - 30, f"Dangerous readings: {counts['dangerous']}")
        pdf.save()
        buffer.seek(0)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = 'attachment; filename="air_quality_report.pdf"'
        return response
    return render(request, "monitoring/reports.html", {"nodes": SensorNode.objects.all(), "averages": averages, "maxima": maxima, "minima": minima, "counts": counts})


@user_passes_test(is_administrator)
def settings(request):
    setting = SystemSetting.objects.first() or SystemSetting.objects.create()
    form = SystemSettingForm(request.POST or None, instance=setting)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "System settings updated.")
        return redirect("settings")
    return render(request, "monitoring/settings.html", {
        "form": form,
        "nodes": SensorNode.objects.all(),
    })
