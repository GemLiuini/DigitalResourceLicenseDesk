from django.shortcuts import render


def csrf_error(request, reason=""):
    return render(
        request,
        "error.html",
        {"code": 403, "reason": "页面登录状态已改变，请刷新后重试。"},
        status=403,
    )
