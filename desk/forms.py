import re
from datetime import timedelta

from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.utils import timezone

from .models import Resource


class LoginForm(forms.Form):
    def __init__(self, *args, throttled=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.throttled = throttled

    username = forms.CharField(
        label="账号",
        max_length=32,
        widget=forms.TextInput(attrs={"autocomplete": "username", "placeholder": "输入登录账号"}),
    )
    password = forms.CharField(
        label="密码",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "placeholder": "输入密码"}
        ),
    )

    def clean(self):
        data = super().clean()
        if self.throttled:
            raise forms.ValidationError("登录尝试过于频繁，请一分钟后再试。")
        if "username" in data and "password" in data:
            self.user = authenticate(username=data["username"].lower(), password=data["password"])
            if self.user is None:
                raise forms.ValidationError("账号或密码不正确，或账号已停用。")
        return data


class RegisterForm(forms.Form):
    display_name = forms.CharField(
        label="显示名称",
        max_length=20,
        widget=forms.TextInput(attrs={"placeholder": "姓名或昵称", "autocomplete": "nickname"}),
    )
    username = forms.CharField(
        label="登录账号",
        min_length=3,
        max_length=32,
        widget=forms.TextInput(
            attrs={"placeholder": "3–32 位字母、数字或下划线", "autocomplete": "username"}
        ),
    )
    password = forms.CharField(
        label="密码",
        max_length=128,
        min_length=8,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"placeholder": "至少 8 位，避免常用密码", "autocomplete": "new-password"}
        ),
    )
    confirm = forms.CharField(
        label="确认密码",
        max_length=128,
        strip=False,
        widget=forms.PasswordInput(
            attrs={"placeholder": "再次输入密码", "autocomplete": "new-password"}
        ),
    )

    def clean_username(self):
        name = self.cleaned_data["username"].lower()
        if not re.fullmatch("[a-z0-9_]{3,32}", name):
            raise forms.ValidationError("请使用英文字母、数字或下划线。")
        if User.objects.filter(username__iexact=name).exists():
            raise forms.ValidationError("账号已存在，请更换。")
        return name

    def clean_password(self):
        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def clean(self):
        data = super().clean()
        if data.get("confirm") and data.get("password") and data["password"] != data["confirm"]:
            self.add_error("confirm", "两次输入的密码不一致。")
        return data

    def save(self):
        return User.objects.create_user(
            self.cleaned_data["username"],
            first_name=self.cleaned_data["display_name"],
            password=self.cleaned_data["password"],
        )


class LocalDate(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self):
        super().__init__(format="%Y-%m-%dT%H:%M")


class ResourceForm(forms.ModelForm):
    revision = forms.IntegerField(required=False, widget=forms.HiddenInput)

    class Meta:
        model = Resource
        fields = [
            "title",
            "kind",
            "publisher",
            "subject",
            "cover",
            "summary",
            "body",
            "capacity",
            "duration",
            "valid_from",
            "valid_until",
        ]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "例如，数据可视化导论"}),
            "publisher": forms.TextInput(attrs={"placeholder": "出版社或内容提供方"}),
            "subject": forms.TextInput(attrs={"placeholder": "例如，计算机科学"}),
            "summary": forms.Textarea(
                attrs={"rows": 3, "placeholder": "读者在申请前可以查看的资源概述"}
            ),
            "body": forms.Textarea(
                attrs={
                    "rows": 7,
                    "placeholder": "在这里录入有权分发的内容，读者获得席位后才能查看。空行分段。",
                }
            ),
            "valid_from": LocalDate(),
            "valid_until": LocalDate(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            self.initial["revision"] = self.instance.version
            self.fields["revision"].required = True
        else:
            start = timezone.localtime().replace(microsecond=0, second=0)
            self.initial.update(
                {
                    "valid_from": start,
                    "valid_until": start + timedelta(days=365),
                    "duration": 60,
                    "capacity": 5,
                }
            )
        for k in ("capacity", "duration"):
            self.fields[k].widget.attrs["min"] = 1
        self.fields["capacity"].widget.attrs["max"] = 999
        self.fields["duration"].widget.attrs["max"] = 1440
        self.fields["cover"].widget = forms.RadioSelect(choices=self.fields["cover"].choices)

    def clean(self):
        data = super().clean()
        start, end = data.get("valid_from"), data.get("valid_until")
        if start and end and end <= start:
            self.add_error("valid_until", "授权结束时间必须晚于开始时间。")
        return data
