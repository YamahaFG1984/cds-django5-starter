"""URL patterns for apps.accounts."""

from django.urls import path

from apps.accounts.views import (
    LoginView,
    LogoutView,
    PasswordChangeView,
    ProfileView,
    SendSMSCodeView,
    SMSLoginView,
)

app_name = "accounts"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("login/sms/", SMSLoginView.as_view(), name="login_sms"),
    path("login/sms/send/", SendSMSCodeView.as_view(), name="send_sms_code"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("password/", PasswordChangeView.as_view(), name="password_change"),
]
