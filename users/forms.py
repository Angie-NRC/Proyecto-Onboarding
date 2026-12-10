from django import forms

from users.models import CustomUser

AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_EXTENSIONES = (".jpg", ".jpeg", ".png")


class AvatarForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ["avatar"]

    def clean_avatar(self):
        avatar = self.cleaned_data.get("avatar")
        if not avatar or not hasattr(avatar, "size"):
            return avatar
        nombre = (getattr(avatar, "name", "") or "").lower()
        if not nombre.endswith(AVATAR_EXTENSIONES):
            raise forms.ValidationError(
                "Formato no permitido. Usa una imagen JPG o PNG."
            )
        if avatar.size > AVATAR_MAX_BYTES:
            raise forms.ValidationError(
                "La imagen supera el tamaño máximo de 2 MB."
            )
        return avatar
