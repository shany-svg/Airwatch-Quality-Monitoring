from django import forms
from .models import SensorNode, SystemSetting


class SensorNodeForm(forms.ModelForm):
    class Meta:
        model = SensorNode
        fields = [
            "node_id", "node_name", "location", "description", "is_active",
            "temperature_low", "temperature_high", "humidity_low", "humidity_high",
            "aqi_warning", "aqi_dangerous", "eco2_warning", "eco2_dangerous",
            "tvoc_warning", "tvoc_dangerous",
        ]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        threshold_pairs = [
            ("temperature_low", "temperature_high", "Temperature"),
            ("humidity_low", "humidity_high", "Humidity"),
            ("aqi_warning", "aqi_dangerous", "AQI"),
            ("eco2_warning", "eco2_dangerous", "eCO2"),
            ("tvoc_warning", "tvoc_dangerous", "TVOC"),
        ]
        for lower_name, upper_name, label in threshold_pairs:
            lower = cleaned_data.get(lower_name)
            upper = cleaned_data.get(upper_name)
            if lower is not None and upper is not None and lower >= upper:
                self.add_error(upper_name, f"{label} upper/danger limit must be greater than the lower/warning limit.")
        return cleaned_data

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
        self.fields["is_active"].widget.attrs["class"] = "form-check-input"
        if self.instance.pk is None:
            defaults = SystemSetting.objects.first()
            if defaults:
                self.initial.update({
                    "temperature_low": defaults.temperature_low,
                    "temperature_high": defaults.temperature_high,
                    "humidity_low": defaults.humidity_low,
                    "humidity_high": defaults.humidity_high,
                    "aqi_warning": defaults.aqi_warning,
                    "eco2_warning": defaults.eco2_warning,
                    "eco2_dangerous": defaults.eco2_dangerous,
                    "tvoc_warning": defaults.tvoc_warning,
                    "tvoc_dangerous": defaults.tvoc_dangerous,
                })


class SystemSettingForm(forms.ModelForm):
    class Meta:
        model = SystemSetting
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
